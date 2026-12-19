"""
Public, key-authenticated API: /v1.

The /api/* routes serve the web app and may change with it; /v1 is the stable contract for customers'
own code, Slack and Teams bots, spreadsheets, Zapier and the like. Every request carries an account's API
key (Authorization: Bearer di_live_..., or X-API-Key) and counts against the account's monthly allowance
(Free 30, Pro 3,000, Team 15,000, Institutional 100,000; set in the api_plans table).

Metering happens in the database in one statement (api_key_consume), so concurrent requests cannot overrun
an allowance, and a request is refused (429) rather than served uncounted if the database cannot be reached.
Keys are stored only as SHA-256 hashes. Responses are never cached at the edge: a cached copy would be
served to callers without a key and without counting.
"""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import datetime, timezone
from typing import Awaitable, Callable, Literal, Optional

import httpx
from fastapi import APIRouter, FastAPI, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse

from pydantic import BaseModel, Field

from src import hosted_market as hm

log = logging.getLogger("deal_intel.public_api")

router = APIRouter(prefix="/v1")

KEY_PATTERN = re.compile(r"^di_live_[0-9a-f]{48}$")
DOCS_URL = "https://deal-intelligence.app/developers"


class PublicApiError(Exception):
    def __init__(self, status: int, code: str, message: str, headers: Optional[dict] = None):
        super().__init__(message)
        self.status, self.code, self.message, self.headers = status, code, message, headers or {}


async def _error_response(request: Request, exc: PublicApiError) -> JSONResponse:
    # A request that passed the key check was counted, so its error still reports the remaining allowance.
    counted = getattr(request.state, "quota", None)
    headers = {**(quota_headers(counted) if counted else {}), "Cache-Control": "no-store", **exc.headers}
    return JSONResponse({"error": {"code": exc.code, "message": exc.message, "docs": DOCS_URL}},
                        status_code=exc.status, headers=headers)


def install(app: FastAPI) -> None:
    app.include_router(router)
    app.add_exception_handler(PublicApiError, _error_response)


def presented_key(request: Request) -> Optional[str]:
    auth = request.headers.get("authorization", "")
    if auth[:7].lower() == "bearer ":
        return auth[7:].strip()
    return (request.headers.get("x-api-key") or "").strip() or None


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def _epoch(iso: Optional[str]) -> Optional[int]:
    if not iso:
        return None
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    return int((dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)).timestamp())


def quota_headers(status: dict) -> dict:
    out = {"X-RateLimit-Limit": str(status.get("limit", 0)), "X-RateLimit-Remaining": str(status.get("remaining", 0))}
    reset = _epoch(status.get("resets_at"))
    if reset:
        out["X-RateLimit-Reset"] = str(reset)
    return out


# The API's areas. Institutional contracts differ by firm, so the owner can limit an Institutional account to the
# areas its contract covers; Pro and Team always include every area of their plan.
API_SCOPES = {
    "deals": "Deals", "events": "Events", "investors": "Investors", "countries": "Countries",
    "markets": "Markets", "elections": "Election data", "election_results": "Election results and accreditation",
    "election_alerts": "Election alerts",
}


def scope_of(path: str) -> Optional[str]:
    """The area a request falls in, from its path ("/v1/markets/quote" -> "markets"); None for the index and usage."""
    parts = [p for p in path.split("/") if p]
    if parts and parts[0] == "v1":
        parts = parts[1:]
    if not parts or parts[0] == "usage":
        return None
    head = parts[0]
    if head == "elections":
        rest = parts[1] if len(parts) > 1 else ""
        if rest in ("results", "accreditation"):
            return "election_results"
        if rest == "alerts":
            return "election_alerts"
        return "elections"
    return head if head in API_SCOPES else None


async def _consume(client: httpx.AsyncClient, key: str, count: bool, scope: Optional[str]) -> httpx.Response:
    args = {"p_hash": key_hash(key), "p_count": count}
    if scope:
        r = await hm._rpc(client, "api_key_consume", {**args, "p_scope": scope})
        # Until the database knows about areas, ask the way it understands; nothing is limited by area then.
        if r.status_code != 404 and "PGRST202" not in r.text:
            return r
    return await hm._rpc(client, "api_key_consume", args)


async def authorize(request: Request, response: Response, count: bool = True) -> dict:
    """Check the key and count the request. Raises PublicApiError (401, 429 or 503)."""
    key = presented_key(request)
    if not key:
        raise PublicApiError(401, "missing_key", "Send your API key as 'Authorization: Bearer <key>'.",
                             {"WWW-Authenticate": "Bearer"})
    if not KEY_PATTERN.match(key):
        raise PublicApiError(401, "invalid_key", "That is not a valid API key.", {"WWW-Authenticate": "Bearer"})
    if not hm._configured():
        raise PublicApiError(503, "unavailable", "The API is not configured.")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await _consume(client, key, count, scope_of(request.url.path))
    except httpx.HTTPError as exc:
        log.warning("api_key_consume unreachable: %r", exc)
        raise PublicApiError(503, "unavailable", "Usage could not be checked. Try again shortly.", {"Retry-After": "30"})
    if r.status_code != 200:
        log.error("api_key_consume failed: %s %s", r.status_code, r.text[:200])
        raise PublicApiError(503, "unavailable", "Usage could not be checked. Try again shortly.", {"Retry-After": "30"})
    status = r.json() or {}
    if not status.get("ok"):
        if status.get("reason") == "quota_exceeded":
            headers = quota_headers(status)
            reset = _epoch(status.get("resets_at"))
            if reset:
                headers["Retry-After"] = str(max(reset - int(datetime.now(timezone.utc).timestamp()), 60))
            raise PublicApiError(429, "quota_exceeded",
                                 f"Your {status.get('plan', 'free')} plan's {status.get('limit')} requests this month "
                                 "are used up. Upgrade, or wait for the allowance to reset.", headers)
        if status.get("reason") == "not_in_contract":
            area = API_SCOPES.get(str(status.get("scope")), str(status.get("scope")))
            raise PublicApiError(403, "not_in_contract",
                                 f"{area} is not part of your organisation's contract. Contact info@deal-intelligence.app "
                                 "to add it.")
        raise PublicApiError(401, "invalid_key", "That API key does not exist or has been revoked.",
                             {"WWW-Authenticate": "Bearer"})
    request.state.quota = status
    response.headers.update(quota_headers(status))
    response.headers["Cache-Control"] = "no-store"
    return status


def _country(value: Optional[str]) -> Optional[str]:
    """An ISO code or a country name ("Kenya", "Ivory Coast") as the ISO code the data uses; unknown values pass
    through so the handler can answer with its own 404."""
    if not value:
        return None
    from src.data import africa_countries as ac
    hit = ac.get(value) or next(iter(ac.countries_in_text(value)), None)
    return hit.iso2 if hit else value


async def _call(fn: Callable[[], Awaitable]) -> object:
    """Run an underlying handler, turning its errors into the public error shape."""
    try:
        return await fn()
    except HTTPException as exc:
        code = {400: "bad_request", 404: "not_found", 422: "invalid_request", 503: "unavailable"}.get(exc.status_code, "error")
        raise PublicApiError(exc.status_code, code, str(exc.detail)) from None


# ── Endpoints ────────────────────────────────────────────────────────────────

@router.get("")
async def index() -> JSONResponse:
    """What the API offers. Needs no key and is not counted."""
    return JSONResponse({"name": "Deal Intelligence API", "version": "v1", "docs": DOCS_URL,
                         "auth": "Authorization: Bearer <your key>", "endpoints": [
                             f"GET /v1/{p}" for p in (
                                 "usage", "deals", "deals/{id}", "events", "investors", "investors/{name}",
                                 "countries", "countries/{code}", "markets/overview", "markets/screener",
                                 "markets/search", "markets/quote", "markets/history", "elections/news", "elections/summary",
                                 "elections/incidents", "elections/areas", "elections/polling-units",
                                 "elections/polling-units/{code}", "elections/results", "elections/results/sheets",
                                 "elections/accreditation", "elections/alerts", "elections/live",
                                 "elections/governorship")]},
                        headers={"Cache-Control": "public, max-age=3600"})


@router.get("/usage")
async def usage(request: Request, response: Response) -> dict:
    """This month's allowance and use for the key's account. Not counted."""
    s = await authorize(request, response, count=False)
    return {"plan": s.get("plan"), "limit": s.get("limit"), "used": s.get("used"),
            "remaining": s.get("remaining"), "resets_at": s.get("resets_at")}


@router.get("/deals")
async def deals(request: Request, response: Response, q: str = Query("", max_length=120),
                country: Optional[str] = Query(None, max_length=60), type: Optional[str] = Query(None, max_length=40),
                sector: Optional[str] = Query(None, max_length=60), investor: Optional[str] = Query(None, max_length=120),
                since: Optional[str] = Query(None, max_length=10), until: Optional[str] = Query(None, max_length=10),
                min_usd: Optional[float] = Query(None, ge=0), max_usd: Optional[float] = Query(None, ge=0),
                stage: Optional[str] = Query(None, pattern="^(rumoured|announced|completed)$"),
                sort_by: str = Query("relevance", pattern="^(relevance|newest|largest|recently_completed)$"),
                limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100_000)) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.deal_search(q=q, country=_country(country), type=type, sector=sector, investor=investor,
                                              since=since, until=until, min_usd=min_usd, max_usd=max_usd, stage=stage,
                                              sort_by=sort_by, limit=limit, offset=offset))


@router.get("/deals/{deal_id}")
async def deal(deal_id: str, request: Request, response: Response) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.deal(deal_id))


@router.get("/events")
async def events(request: Request, response: Response, country: Optional[str] = Query(None, max_length=60),
                 type: Optional[str] = Query(None, max_length=40), since: Optional[str] = Query(None, max_length=10),
                 q: str = Query("", max_length=120), limit: int = Query(50, ge=1, le=200),
                 offset: int = Query(0, ge=0, le=100_000)) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.event_feed(country=_country(country), type=type, since=since, q=q, limit=limit, offset=offset))


@router.get("/investors")
async def investors(request: Request, response: Response, role: Optional[str] = Query(None, max_length=20),
                    kind: Optional[str] = Query(None, max_length=40), sector: Optional[str] = Query(None, max_length=60),
                    country: Optional[str] = Query(None, max_length=60), stage: Optional[str] = Query(None, max_length=40),
                    type: Optional[str] = Query(None, max_length=40), since: Optional[str] = Query(None, max_length=10),
                    until: Optional[str] = Query(None, max_length=10), min_usd: Optional[float] = Query(None, ge=0),
                    max_usd: Optional[float] = Query(None, ge=0), lead_only: bool = False,
                    limit: int = Query(25, ge=1, le=100), offset: int = Query(0, ge=0, le=100_000)) -> dict:
    await authorize(request, response)
    out = await _call(lambda: hm.investor_board(role=role, kind=kind, sector=sector, country=country, stage=stage,
                                                type=type, since=since, until=until, min_usd=min_usd, max_usd=max_usd,
                                                lead_only=lead_only, limit=limit, offset=offset))
    out.pop("registry", None)          # the full investor registry is large and belongs to the app's filters
    return out


@router.get("/investors/fit")
async def investor_fit(request: Request, response: Response,
                       sector: Optional[str] = Query(None, max_length=60),
                       country: Optional[str] = Query(None, max_length=60),
                       stage: Optional[str] = Query(None, max_length=40),
                       target_round_usd: Optional[float] = Query(None, gt=0, le=20_000_000_000),
                       limit: int = Query(25, ge=1, le=100)) -> dict:
    await authorize(request, response)
    if not any((sector, country, stage, target_round_usd is not None)):
        raise HTTPException(422, "Give at least one of sector, country, stage, or target round size.")
    out = await _call(lambda: hm.investor_fit(sector=sector, country=country, stage=stage,
                                              target_round_usd=target_round_usd, limit=limit))
    return out


@router.get("/investors/{name}")
async def investor(name: str, request: Request, response: Response) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.investor(name))


@router.get("/countries")
async def countries(request: Request, response: Response) -> dict:
    await authorize(request, response)
    return await _call(hm.countries)


@router.get("/countries/compare")
async def countries_compare(request: Request, response: Response,
                            codes: str = Query(..., max_length=40, description="Two to four ISO codes or names, comma separated")) -> dict:
    """Two to four countries side by side: risk, deal flow, investor origin, market, rates, currency, IMF outlook."""
    await authorize(request, response)
    return await _call(lambda: hm.countries_compare(",".join(_country(c) or c for c in codes.split(","))))


@router.get("/countries/{code}")
async def country(code: str, request: Request, response: Response) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.country(_country(code)))


@router.get("/countries/{code}/dashboard")
async def country_dashboard(code: str, request: Request, response: Response) -> dict:
    """The country's market, rates and currency, investor origin, benchmarks against Africa, elections and IMF outlook."""
    await authorize(request, response)
    return await _call(lambda: hm.country_dashboard_view(_country(code)))


@router.get("/elections")
async def election_list(request: Request, response: Response) -> dict:
    """The elections monitored: key, country, dates, electoral body, regions and what is covered for each."""
    from src import election_feed
    await authorize(request, response)
    return {"elections": election_feed.elections()}


@router.get("/elections/candidates")
async def election_candidates(request: Request, response: Response,
                              office: Optional[str] = Query(None, max_length=30), state: Optional[str] = Query(None, max_length=40),
                              constituency: Optional[str] = Query(None, max_length=80), party: Optional[str] = Query(None, max_length=10),
                              q: str = Query("", max_length=80), limit: int = Query(100, ge=1, le=500),
                              offset: int = Query(0, ge=0, le=100_000)) -> dict:
    """Nigeria's 2027 governorship (with running mates), Senate and House of Representatives candidates from INEC's
    final lists: office, state, constituency, party, age, gender and INEC's remarks (e.g. court orders)."""
    from src import ng_candidates
    await authorize(request, response)
    try:
        return await run_in_threadpool(ng_candidates.search, office, state, constituency, party, q, limit, offset)
    except ValueError as e:
        raise PublicApiError(400, "bad_request", str(e))


@router.get("/elections/polls")
async def election_polls(request: Request, response: Response, election: str = Query("ng-2027", max_length=20)) -> dict:
    """Published opinion polls (pollster, fieldwork, sample, method, shares, source), an average of each pollster's
    latest poll in the last 90 days weighted by the square root of its sample, and recent stories tagged as polls.
    Pro plan and above."""
    from src import election_live, election_polls
    status = await authorize(request, response)
    if status.get("plan") not in election_live.PLANS:
        raise PublicApiError(403, "plan_required", "Polls come with the Pro plan and above.")

    async def run():
        return await run_in_threadpool(election_polls.polls, election)
    return await _call(run)


@router.get("/elections/export")
async def election_export(request: Request, response: Response, dataset: str = Query(..., max_length=20),
                          election: Optional[str] = Query(None, max_length=40), since: Optional[str] = Query(None, max_length=10),
                          state: Optional[str] = Query(None, max_length=40), office: Optional[str] = Query(None, max_length=30)):
    """CSV download of an election dataset: news, incidents, live (results), history or candidates. Team plan and
    above."""
    from fastapi.responses import Response as RawResponse

    from src import election_export
    status = await authorize(request, response)
    if status.get("plan") not in ("team", "institutional"):
        raise PublicApiError(403, "plan_required", "CSV exports come with the Team plan and above.")
    try:
        name, text = await run_in_threadpool(election_export.export, dataset, election, since, state, office)
    except ValueError as e:
        raise PublicApiError(400, "bad_request", str(e))
    headers = {k: v for k, v in response.headers.items() if k.lower().startswith("x-ratelimit")}
    headers["Content-Disposition"] = f'attachment; filename="{name}"'
    return RawResponse(content=text, media_type="text/csv; charset=utf-8", headers=headers)


@router.get("/elections/history")
async def election_history(request: Request, response: Response, state: Optional[str] = Query(None, max_length=40)) -> dict:
    """Nigeria's presidential results by state in 2015, 2019 and 2023 as INEC declared them, with each candidate's
    share: the baseline for swings. Without `state`, every state and the national totals."""
    from src.data import live_elections as le
    from src.data import ng_results_history as hist
    await authorize(request, response)
    if state:
        unit = le.spec("ng-2027")["unit"](state)
        if not unit:
            raise PublicApiError(400, "bad_request", "state must be a Nigerian state or FCT.")
        return {**hist.history(unit), "sources": hist.__doc__.strip()}
    return {**hist.history(), "sources": hist.__doc__.strip()}


@router.get("/elections/live")
async def election_live(request: Request, response: Response, election: str = Query("gm-2026", max_length=40)) -> dict:
    """Live results as the electoral commission declares them, unit by unit (The Gambia's constituencies, gm-2026;
    Nigeria's states, ng-2027; a governorship race's LGAs, ng-2027-gov-<state>, e.g. ng-2027-gov-lagos): tallies,
    units won, margins, turnout once an area is complete, the 25% spread test (two-thirds of the states, or of the
    state's LGAs for governor), and each unit's result with its source. Pro and above."""
    from src import election_live
    status = await authorize(request, response)
    if status.get("plan") not in election_live.PLANS:
        raise PublicApiError(403, "plan_required", "Live results come with the Pro plan and above.")

    async def run():
        return await run_in_threadpool(election_live.results, election)
    return await _call(run)


@router.get("/elections/governorship")
async def election_governorship(request: Request, response: Response) -> dict:
    """The 28 governorship races of 6 February 2027 at a glance: each state's LGAs in, leader, margin, 25% spread
    and 2023 winner. A race's full results: /elections/live?election=ng-2027-gov-<state>. Pro and above."""
    from src import election_live
    status = await authorize(request, response)
    if status.get("plan") not in election_live.PLANS:
        raise PublicApiError(403, "plan_required", "Live results come with the Pro plan and above.")

    async def run():
        return await run_in_threadpool(election_live.governorship)
    return await _call(run)


@router.get("/elections/news")
async def election_news(request: Request, response: Response, candidate: Optional[str] = Query(None, max_length=80),
                        party: Optional[str] = Query(None, max_length=10), state: Optional[str] = Query(None, max_length=30),
                        topic: Optional[str] = Query(None, max_length=30), race: Optional[str] = Query(None, max_length=30),
                        q: str = Query("", max_length=120), since: Optional[str] = Query(None, max_length=10),
                        limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=100_000),
                        lga: Optional[str] = Query(None, max_length=60), election: Optional[str] = Query(None, max_length=20)) -> dict:
    """Election coverage: one record per story, every outlet's report attached, tagged by party, state or region,
    topic, race and any incident reported (Nigeria also by candidate and LGA). `election` picks one election
    (see /v1/elections); without it, every monitored election."""
    from src import election_feed
    await authorize(request, response)

    async def run():
        return await run_in_threadpool(election_feed.search, candidate=candidate, party=party, state=state,
                                       topic=topic, race=race, q=q, since=since, limit=limit, offset=offset, lga=lga,
                                       election=election)
    return await _call(run)


@router.get("/elections/incidents")
async def election_incidents(request: Request, response: Response, state: Optional[str] = Query(None, max_length=30),
                             lga: Optional[str] = Query(None, max_length=60), type: Optional[str] = Query(None, max_length=30),
                             severity: Optional[str] = Query(None, max_length=10), since: Optional[str] = Query(None, max_length=10),
                             limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=100_000),
                             group: bool = False, election: Optional[str] = Query(None, max_length=20)) -> dict:
    """Election incidents reported in the news (violence, thuggery, abduction, arson, ballot snatching, vote buying,
    intimidation, BVAS or IReV failures, logistics, arrests, hate speech), with severity and location."""
    from src import election_feed
    await authorize(request, response)

    async def run():
        return await run_in_threadpool(election_feed.incident_feed, state, lga, type, severity, since, limit, offset, group,
                                       election)
    return await _call(run)


@router.get("/elections/summary")
async def election_summary(request: Request, response: Response, days: int = Query(7, ge=1, le=90),
                           election: Optional[str] = Query(None, max_length=20)) -> dict:
    """Coverage counts per candidate, party, state, topic and race over the last `days` days."""
    from src import election_feed
    await authorize(request, response)

    async def run():
        return await run_in_threadpool(election_feed.summary, days, election)
    return await _call(run)


@router.get("/elections/areas")
async def election_areas(request: Request, response: Response, state: Optional[str] = Query(None, max_length=40),
                         lga: Optional[str] = Query(None, max_length=3)) -> dict:
    """INEC's delimitation one level at a time: the states; a state's LGAs; an LGA's wards, with polling-unit counts."""
    from src import polling_units
    await authorize(request, response)

    async def run():
        rows = await run_in_threadpool(polling_units.areas, state, lga)
        level = "wards" if lga else "lgas" if state else "states"
        return {"level": level, "count": len(rows), level: rows}
    return await _call(run)


@router.get("/elections/polling-units")
async def election_polling_units(request: Request, response: Response, state: Optional[str] = Query(None, max_length=40),
                                 lga: Optional[str] = Query(None, max_length=3), ward: Optional[str] = Query(None, max_length=3),
                                 q: str = Query("", max_length=80), limit: int = Query(100, ge=1, le=500),
                                 offset: int = Query(0, ge=0, le=200_000)) -> dict:
    """Polling units in a ward (state, lga and ward codes), or matching a name (q), optionally within a state."""
    from src import polling_units
    await authorize(request, response)

    async def run():
        return await run_in_threadpool(polling_units.units, state, lga, ward, q, limit, offset)
    return await _call(run)


@router.get("/elections/polling-units/{code:path}")
async def election_polling_unit(code: str, request: Request, response: Response) -> dict:
    """One polling unit by INEC code, SS/LL/WW/UUU (slashes or hyphens)."""
    from src import polling_units
    await authorize(request, response)

    async def run():
        return await run_in_threadpool(polling_units.unit, code)
    return await _call(run)


# ── Results and accreditation (Institutional plan) ───────────────────────────

class SheetSubmission(BaseModel):
    election: str = Field("presidential-2027", max_length=40)
    pu_code: str = Field(..., max_length=20)
    image_base64: Optional[str] = Field(None, max_length=4_300_000)
    content_type: Optional[str] = Field(None, max_length=30)
    image_url: Optional[str] = Field(None, max_length=1000)


class SheetReview(BaseModel):
    status: Literal["verified", "rejected", "needs_review"]
    corrections: Optional[dict] = None


async def _institutional(request: Request, response: Response) -> str:
    """The account behind an Institutional key: results data is kept per account."""
    owner, plan = await _account(request, response)
    if plan != "institutional":
        raise PublicApiError(403, "plan_required", "Results and accreditation are part of the Institutional plan.")
    return owner


async def _account(request: Request, response: Response) -> tuple[str, str]:
    """(account, plan) behind the key; per-account data needs both."""
    status = await authorize(request, response)
    account = status.get("account")
    if not account and status.get("key_id"):
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await hm._rpc(client, "api_key_account", {"p_key_id": status["key_id"]})
            account = r.json() if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            account = None
    if not account:
        raise PublicApiError(503, "unavailable", "The account behind this key could not be identified.")
    return str(account), str(status.get("plan") or "free")


@router.post("/elections/results/sheets")
async def submit_result_sheet(body: SheetSubmission, request: Request, response: Response) -> dict:
    """Submit a polling-unit result sheet (Form EC8A) as a base64 image or an https link. It is read, checked
    against arithmetic, the words beside the figures and INEC's polling-unit list, and stored as provisional (every
    check passed) or needs_review."""
    import base64
    import binascii
    from src import election_results
    owner = await _institutional(request, response)
    upload = None
    if body.image_base64:
        try:
            upload = base64.b64decode(body.image_base64.split(",")[-1], validate=True)
        except (binascii.Error, ValueError):
            raise PublicApiError(400, "bad_request", "image_base64 is not valid base64.")
    who = (presented_key(request) or "")[:16]

    async def run():
        return await run_in_threadpool(election_results.submit, owner, body.election, body.pu_code, upload,
                                       body.content_type, body.image_url) | {"submitted_with": who}
    return await _call(run)


@router.get("/elections/results/sheets")
async def list_result_sheets(request: Request, response: Response, election: str = Query("presidential-2027", max_length=40),
                             state: Optional[str] = Query(None, max_length=40), lga: Optional[str] = Query(None, max_length=3),
                             ward: Optional[str] = Query(None, max_length=3),
                             status: Optional[Literal["needs_review", "provisional", "verified", "rejected"]] = None,
                             limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=200_000)) -> dict:
    """This account's submitted sheets, newest first; status=needs_review is the review queue."""
    from src import election_results
    owner = await _institutional(request, response)

    async def run():
        return await run_in_threadpool(election_results.sheets, owner, election, state, lga, ward, status, limit, offset)
    return await _call(run)


@router.post("/elections/results/sheets/{sheet_id}/review")
async def review_result_sheet(sheet_id: str, body: SheetReview, request: Request, response: Response) -> dict:
    """A person's decision on a sheet: verified, rejected or back to needs_review, with any corrections
    ({"figures": {"valid": 412}, "votes": {"APC": 210}}). A corrected sheet must pass the checks to be verified."""
    from src import election_results
    owner = await _institutional(request, response)
    if not re.fullmatch(r"[0-9a-f-]{36}", sheet_id):
        raise PublicApiError(400, "bad_request", "That is not a sheet id.")

    async def run():
        return await run_in_threadpool(election_results.review, owner, sheet_id, body.status, body.corrections)
    return await _call(run)


class SheetImport(BaseModel):
    election: str = Field("presidential-2027", max_length=40)
    sheets: list[dict] = Field(..., min_length=1, max_length=2000)


@router.post("/elections/results/sheets/import")
async def import_result_sheets(body: SheetImport, request: Request, response: Response) -> dict:
    """Queue up to 2,000 polling-unit sheet links at a time ([{pu_code, image_url, priority}]), from IReV downloads or
    your own collection. They are read by the scheduled job, highest priority first, within the daily reading budget,
    through the same reading and checks as a single submission. Institutional plan."""
    from src import election_results
    owner = await _institutional(request, response)

    async def run():
        return await run_in_threadpool(election_results.queue, owner, body.election, body.sheets)
    return await _call(run)


@router.get("/elections/results/queue")
async def result_sheet_queue(request: Request, response: Response,
                             election: str = Query("presidential-2027", max_length=40)) -> dict:
    """Your imported sheets by status (queued, reading, read, failed), the latest failures and the daily budget."""
    from src import election_results
    owner = await _institutional(request, response)

    async def run():
        return await run_in_threadpool(election_results.queue_status, owner, election)
    return await _call(run)


@router.get("/elections/results")
async def election_results_totals(request: Request, response: Response, election: str = Query("presidential-2027", max_length=40),
                                  state: Optional[str] = Query(None, max_length=40), lga: Optional[str] = Query(None, max_length=3),
                                  ward: Optional[str] = Query(None, max_length=3), verified_only: bool = False) -> dict:
    """Votes by party for the country, a state, an LGA or a ward, from this account's sheets only, broken down one
    level below, one sheet per polling unit (verified first, else the latest provisional), with coverage and turnout."""
    from src import election_results
    owner = await _institutional(request, response)

    async def run():
        return await run_in_threadpool(election_results.totals, owner, election, state, lga, ward, verified_only)
    return await _call(run)


@router.get("/elections/accreditation")
async def election_accreditation(request: Request, response: Response, election: str = Query("presidential-2027", max_length=40),
                                 state: Optional[str] = Query(None, max_length=40), lga: Optional[str] = Query(None, max_length=3),
                                 ward: Optional[str] = Query(None, max_length=3), verified_only: bool = False) -> dict:
    """Registered and accredited voters, turnout and sheet coverage, from the result sheets received."""
    from src import election_results
    owner = await _institutional(request, response)

    async def run():
        t = await run_in_threadpool(election_results.totals, owner, election, state, lga, ward, verified_only)
        keep = ("code", "name", "polling_units", "sheets", "verified", "registered", "accredited", "votes_cast",
                "turnout", "coverage")
        return {k: t[k] for k in ("election", "scope", "counted", "breakdown", "polling_units", "sheets", "verified",
                                  "registered", "accredited", "votes_cast", "turnout", "coverage")} | {
            "groups": [{k: g.get(k) for k in keep} for g in t.get("groups", [])]}
    return await _call(run)


async def _granted_election_alerts(owner: str) -> Optional[int]:
    """The election-alert allowance the owner granted this account, or None to follow its plan."""
    try:
        from src import plans
        value = (await plans.limits(owner, fresh=True)).get("election_alerts_max")
        return int(value) if value is not None else None
    except Exception:                            # noqa: BLE001  the plan's allowance still applies
        return None


class ElectionAlertBody(BaseModel):
    name: str = Field("Election alert", max_length=80)
    webhook_url: Optional[str] = Field(None, max_length=500)
    email: bool = False
    filters: Optional[dict] = None


@router.post("/elections/alerts")
async def create_election_alert(body: ElectionAlertBody, request: Request, response: Response) -> dict:
    """Push election incidents (or, on Team and above, all coverage) matching filters to a Slack, Teams, Discord,
    Google Chat or JSON webhook as they are collected. Pro 2 alerts, Team 5, Institutional 25; messages uncapped. filters: kind (incidents | news), min_severity, states, lgas, incident_types, candidates,
    parties, topics; white_label (true) sends messages without the product's name or links."""
    from src import election_alerts
    owner, plan = await _account(request, response)
    granted = await _granted_election_alerts(owner)

    async def run():
        return await run_in_threadpool(election_alerts.create, owner, body.name, body.webhook_url, body.filters, plan,
                                       body.email, granted)
    return await _call(run)


@router.get("/elections/alerts")
async def list_election_alerts(request: Request, response: Response) -> dict:
    """This account's election alerts, with how many stories each has sent, and the plan's allowance."""
    from src import election_alerts
    owner, plan = await _account(request, response)

    async def run():
        rows = await run_in_threadpool(election_alerts.list_for, owner)
        return {"alerts": rows, "allowance": election_alerts.allowance(plan), "plan": plan}
    return await _call(run)


@router.delete("/elections/alerts/{alert_id}")
async def delete_election_alert(alert_id: str, request: Request, response: Response) -> dict:
    from src import election_alerts
    owner, plan = await _account(request, response)
    if not re.fullmatch(r"[0-9a-f-]{36}", alert_id):
        raise PublicApiError(400, "bad_request", "That is not an alert id.")

    async def run():
        return await run_in_threadpool(election_alerts.delete, owner, alert_id)
    return await _call(run)


@router.post("/elections/alerts/{alert_id}/backfill")
async def backfill_election_alert(alert_id: str, request: Request, response: Response,
                                  days: int = Query(3, ge=1, le=7)) -> dict:
    """Send the alert's matching stories from the last `days` days now (stories already sent are skipped)."""
    from src import election_alerts
    owner, plan = await _account(request, response)
    if not re.fullmatch(r"[0-9a-f-]{36}", alert_id):
        raise PublicApiError(400, "bad_request", "That is not an alert id.")

    async def run():
        return await run_in_threadpool(election_alerts.backfill, owner, alert_id, days, plan)
    return await _call(run)


@router.post("/elections/alerts/{alert_id}/test")
async def test_election_alert(alert_id: str, request: Request, response: Response) -> dict:
    """Send a clearly marked sample to the alert's webhook."""
    from src import election_alerts
    owner, plan = await _account(request, response)
    if not re.fullmatch(r"[0-9a-f-]{36}", alert_id):
        raise PublicApiError(400, "bad_request", "That is not an alert id.")

    async def run():
        return await run_in_threadpool(election_alerts.test, owner, alert_id)
    return await _call(run)


@router.get("/markets/overview")
async def markets_overview(request: Request, response: Response) -> dict:
    await authorize(request, response)
    return await _call(hm.markets_overview)


@router.get("/markets/screener")
async def markets_screener(
    request: Request, response: Response, exchange: Optional[str] = Query(None, max_length=8),
    sector: Optional[str] = Query(None, max_length=60), min_mcap_usd: Optional[float] = Query(None, ge=0),
    q: Optional[str] = Query(None, max_length=80),
    sort: Literal["mcap", "chg_1d", "ytd", "value", "name", "pe", "dividend"] = "mcap",
    include_stale: bool = False, limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=100_000),
) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.markets_screener(exchange=exchange, sector=sector, min_mcap_usd=min_mcap_usd, q=q,
                                                   sort=sort, include_stale=include_stale, limit=limit, offset=offset))


@router.get("/markets/search")
async def markets_search(request: Request, response: Response, q: str = Query(..., min_length=2, max_length=80),
                         limit: int = Query(10, ge=1, le=25)) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.markets_search(q=q, limit=limit))


@router.get("/markets/history")
async def markets_history(request: Request, response: Response, exchange: str = Query(..., max_length=8),
                          symbol: str = Query(..., max_length=60), since: Optional[str] = Query(None, max_length=10),
                          until: Optional[str] = Query(None, max_length=10)) -> dict:
    """Daily closes for one listing, in local currency and dollars, oldest first, with the change over the period."""
    await authorize(request, response)
    return await _call(lambda: hm.markets_history(exchange=exchange, symbol=symbol, since=since, until=until))


@router.get("/markets/quote")
async def markets_quote(request: Request, response: Response, exchange: str = Query(..., max_length=8),
                        symbol: str = Query(..., max_length=20)) -> dict:
    await authorize(request, response)
    return await _call(lambda: hm.markets_quote(exchange=exchange, symbol=symbol))
