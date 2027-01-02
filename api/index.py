"""HTTP API for the hosted app (Vercel Python function).

Open access, no accounts:
  POST /api/analyse      run the pipeline, store the brief, return its id
  GET  /api/briefs/{id}  fetch a stored brief (ids are random UUIDs: share links)
  GET  /api/health
  GET  /api/cron/label   daily (Vercel Cron): label briefs' outcomes for calibration
  plus the market-data routes in src/hosted_market.py (countries, deals, investors,
  companies, research, watchlists, coverage, evaluation, daily ingestion)

Writes go through Supabase functions that require DEAL_INTEL_API_SECRET, which
only this function holds; the publishable key alone can read a brief by id and
nothing else. Each caller is identified by a salted hash of their IP, never the
IP itself, for a per-visitor daily limit and a global daily cap.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# The filesystem is read-only on Vercel apart from /tmp. Set before the
# pipeline modules import, since they resolve their store paths at import.
os.environ.setdefault("DEAL_INTEL_DATA_DIR", "/tmp/deal-intel-data")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import asyncio  # noqa: E402
import hashlib  # noqa: E402
import json  # noqa: E402
import logging  # noqa: E402
import re  # noqa: E402
import time  # noqa: E402
import uuid  # noqa: E402
from datetime import date, datetime, timedelta, timezone  # noqa: E402

import httpx  # noqa: E402
from fastapi import FastAPI, HTTPException, Request  # noqa: E402
from fastapi.responses import Response  # noqa: E402
from fastapi.concurrency import run_in_threadpool  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel, Field, field_validator  # noqa: E402

from src.request_identity import caller_ip  # noqa: E402

log = logging.getLogger("deal_intel.api")

SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
API_SECRET = os.environ.get("DEAL_INTEL_API_SECRET", "")
# Briefs, research answers and reports each run for up to a few minutes and call the language model, so their
# daily caps keep the hosting within its free allowance even if someone scripts requests: 15 per visitor and
# 100 for everyone together (real use is a few a day). Raise them with the environment variables when needed.
PER_VISITOR_DAILY = int(os.environ.get("DEAL_INTEL_PER_VISITOR_DAILY", "15"))
GLOBAL_DAILY = int(os.environ.get("DEAL_INTEL_GLOBAL_DAILY", "100"))
CRON_SECRET = os.environ.get("CRON_SECRET", "")
ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]

app = FastAPI(title="Deal Intelligence API", docs_url=None, redoc_url=None, openapi_url=None)

# ── Per-IP rate limit ──
# Answers a flood with an immediate 429 before any database or model work, so scripted traffic that bypasses the
# edge cache (for example with changing query strings) costs milliseconds, not seconds. Counted per instance in a
# one-minute fixed window; normal app use is far below the limit. Registered before CORS so CORS wraps the 429.
IP_PER_MINUTE = int(os.environ.get("DEAL_INTEL_IP_PER_MINUTE", "120"))
_ip_window: dict[str, tuple[int, int]] = {}


def _rate_limited(ip: str, now: float) -> bool:
    minute = int(now // 60)
    start, count = _ip_window.get(ip, (minute, 0))
    if start != minute:
        start, count = minute, 0
    count += 1
    _ip_window[ip] = (start, count)
    if len(_ip_window) > 5000:                      # forget earlier minutes so memory stays bounded
        for key in [k for k, (m, _) in _ip_window.items() if m != minute]:
            _ip_window.pop(key, None)
    return count > IP_PER_MINUTE


@app.middleware("http")
async def limit_requests_per_ip(request: Request, call_next):
    if (IP_PER_MINUTE > 0 and request.method != "OPTIONS" and request.url.path != "/robots.txt"
            and not (CRON_SECRET and request.headers.get("authorization") == f"Bearer {CRON_SECRET}")):
        if _rate_limited(caller_ip(request), time.time()):
            return Response('{"detail":"Too many requests. Try again in a minute."}', status_code=429,
                            media_type="application/json",
                            headers={"Retry-After": "60", "Cache-Control": "no-store"})
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS or ["http://localhost:3000"],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "apikey"],
    max_age=600,
)

# Cache only anonymous, read-only market data at Vercel's shared edge.
# Keep analysis, briefs, watchlists, tracking, feedback, admin and cron routes uncached.
_PUBLIC_MARKET_CACHE_EXACT = {
    "/api/countries", "/api/currencies", "/api/coverage", "/api/deals",
    "/api/comparables", "/api/investors", "/api/funds", "/api/events",
    "/api/companies/profile", "/api/valuation", "/api/pulse", "/api/showcase",
    "/api/evaluation", "/api/evaluation/files", "/api/return-forecast",
}


# Deals and events change twice a day and markets at most hourly, so the shared edge cache can hold responses for
# a while; each held response is a function run saved for every visitor in that region. Stale copies are served
# while a fresh one is fetched in the background.
_PUBLIC_MARKET_CACHE_PREFIX = {"/api/markets/": 900, "/api/companies/directory": 1800}


def _public_market_cache_ttl(path: str) -> int | None:
    path = path.rstrip("/") or "/"
    if path == "/api/markets/instruments":
        return 1800
    if path in ("/api/showcase", "/api/evaluation", "/api/return-forecast", "/api/coverage", "/api/currencies"):
        return 3600
    # The deal list feeds the home page and the sitemap: a few minutes. One deal's record is read by its public page,
    # which crawlers walk across thousands of deals: six hours, so a crawl is served from the edge and does not run
    # a function per page. A correction or merge shows within six hours.
    if path == "/api/deals":
        return 300
    if path.startswith("/api/deals/"):
        return 21600
    if path in _PUBLIC_MARKET_CACHE_EXACT:
        return 1800
    if path.startswith("/api/evaluation/files/"):
        return 3600
    if path.startswith(("/api/investors/", "/api/sectors/")):
        return 1800
    if path.startswith("/api/countries/"):
        return 3600 if path.endswith("/history") else 1800
    return next((ttl for prefix, ttl in _PUBLIC_MARKET_CACHE_PREFIX.items() if path.startswith(prefix)), None)


@app.middleware("http")
async def cache_public_market_gets(request: Request, call_next):
    response = await call_next(request)
    if request.method != "GET" or response.status_code >= 400 or "set-cookie" in response.headers:
        return response
    ttl = _public_market_cache_ttl(request.url.path)
    if ttl is not None and "no-store" not in response.headers.get("cache-control", ""):
        response.headers["Cache-Control"] = (
            f"public, max-age=0, s-maxage={ttl}, stale-while-revalidate={ttl * 5}"
        )
    return response


@app.get("/robots.txt", include_in_schema=False)
async def robots_txt() -> Response:
    # The API is for the app, not for search engines: crawlers that follow API links run functions for nothing.
    return Response("User-agent: *\nDisallow: /\n", media_type="text/plain",
                    headers={"Cache-Control": "public, max-age=86400, s-maxage=86400"})


class AnalyseBody(BaseModel):
    company: str = Field(..., min_length=1, max_length=120)
    ticker: str | None = Field(None, max_length=20)
    country: str | None = Field(None, max_length=3)
    lookback_days: int = Field(90, ge=1, le=365)
    compliance: bool = False

    @field_validator("company", "ticker", "country")
    @classmethod
    def strip(cls, v: str | None) -> str | None:
        v = v.strip() if v else v
        return v or None


def _configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY and API_SECRET)


def _headers() -> dict[str, str]:
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json"}


def _client_hash(request: Request) -> str:
    """Salted hash of the caller's IP (Vercel sets x-forwarded-for; the web app's proxy passes the visitor's)."""
    return hashlib.sha256(f"{API_SECRET}:{caller_ip(request)}".encode()).hexdigest()[:32]


async def _rpc(client: httpx.AsyncClient, fn: str, args: dict) -> httpx.Response:
    """Call a Supabase function. A failed connection is retried: the request never reached the
    database, so a retry cannot apply it twice. Anything after the request was sent is not retried."""
    import asyncio
    for attempt in range(3):
        try:
            return await client.post(f"{SUPABASE_URL}/rest/v1/rpc/{fn}", headers=_headers(), json=args)
        except (httpx.ConnectError, httpx.ConnectTimeout):
            if attempt == 2:
                raise
            await asyncio.sleep(0.5 * 2 ** attempt)
    raise AssertionError("unreachable")

@app.get("/api/health")
async def health() -> dict:
    return {
        "ok": True,
        "configured": _configured(),
        "llm": bool(os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("OPENCODE_API_KEY") or os.environ.get("OLLAMA_API_KEY") or os.environ.get("GROQ_API_KEY")),
        "daily_limit": PER_VISITOR_DAILY,
        "global_daily_limit": GLOBAL_DAILY,
    }


def _install_shared_llm_cache() -> None:
    """LLM replies cached in Supabase, so identical requests read the same text on every instance."""
    if not _configured():
        return
    from src.agents.signal_agent import set_shared_llm_cache

    def get(key: str):
        r = httpx.post(f"{SUPABASE_URL}/rest/v1/rpc/llm_cache_get", headers=_headers(),
                       json={"secret": API_SECRET, "p_key": key}, timeout=10)
        return r.json() if r.status_code == 200 else None

    def put(key: str, text: str) -> None:
        httpx.post(f"{SUPABASE_URL}/rest/v1/rpc/llm_cache_put", headers=_headers(),
                   json={"secret": API_SECRET, "p_key": key, "p_text": text}, timeout=10)

    set_shared_llm_cache(get, put)


_install_shared_llm_cache()


def configure_worker_runtime() -> None:
    """Refresh API configuration from Cloudflare bindings after the Worker request begins."""
    global SUPABASE_URL, SUPABASE_KEY, API_SECRET, PER_VISITOR_DAILY, GLOBAL_DAILY
    global CRON_SECRET, ALLOWED_ORIGINS, IP_PER_MINUTE
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
    SUPABASE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "")
    API_SECRET = os.environ.get("DEAL_INTEL_API_SECRET", "")
    PER_VISITOR_DAILY = int(os.environ.get("DEAL_INTEL_PER_VISITOR_DAILY", "15"))
    GLOBAL_DAILY = int(os.environ.get("DEAL_INTEL_GLOBAL_DAILY", "100"))
    CRON_SECRET = os.environ.get("CRON_SECRET", "")
    ALLOWED_ORIGINS = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
    IP_PER_MINUTE = int(os.environ.get("DEAL_INTEL_IP_PER_MINUTE", "120"))
    from src import hosted_market
    hosted_market.configure_worker_runtime()
    _install_shared_llm_cache()


from src.hosted_market import router as market_router  # noqa: E402

app.include_router(market_router)

from src.election_feed import router as election_router  # noqa: E402

app.include_router(election_router)

from src.election_alerts import router as election_alerts_router  # noqa: E402

app.include_router(election_alerts_router)

from src.report_alerts import router as report_alerts_router  # noqa: E402

app.include_router(report_alerts_router)

from src.contact import router as contact_router  # noqa: E402
from src.partner_attribution import router as partner_attribution_router  # noqa: E402
from src.election_live import router as election_live_router  # noqa: E402

app.include_router(election_live_router)

from src.election_polls import router as election_polls_router  # noqa: E402

app.include_router(election_polls_router)

app.include_router(contact_router)
app.include_router(partner_attribution_router)

from src import public_api  # noqa: E402

public_api.install(app)    # /v1: key-authenticated, metered, never edge-cached
from src import billing  # noqa: E402
billing.install(app)       # /api/billing: Paystack checkout, subscription management and webhook


# ── Internal routes serve the web app only ──
# Registered last, so it runs first. /api/* answers trusted callers (the web app's secret, or the scheduled jobs'
# server secret) and refuses everyone else with a pointer to /v1. Cached responses vary on the secret header, so
# Vercel's edge cache can never hand a copy made for the app to a caller without it.
@app.middleware("http")
async def internal_routes_for_the_app_only(request: Request, call_next):
    from src import request_identity as rid
    path = request.url.path
    gated = rid.enforced() and not rid.is_open_path(path)
    if gated and request.method != "OPTIONS" and not rid.trusted(request):
        return Response(json.dumps({"detail": "This endpoint serves the Deal Intelligence app. For programmatic "
                                              "access use the API with a key: https://deal-intelligence.app/developers"}),
                        status_code=403, media_type="application/json", headers={"Cache-Control": "no-store"})
    response = await call_next(request)
    if path.startswith("/api/") and not rid.is_open_path(path):
        vary = response.headers.get("vary", "")
        if rid.CLIENT_HEADER not in vary.lower():
            response.headers["Vary"] = f"{vary}, X-Deal-Intel-Client" if vary else "X-Deal-Intel-Client"
    return response


# Public read-only datasets are shared by every visitor. Let Vercel's edge cache
# absorb repeated identical GETs instead of invoking the Python function each time.
# User-specific watchlists, brief access, analytics, writes, and cron routes are
# deliberately excluded.
_PUBLIC_CACHE_EXACT = {
    "/api/countries",
    "/api/currencies",
    "/api/coverage",
    "/api/deals",
    "/api/comparables",
    "/api/investors",
    "/api/funds",
    "/api/events",
    "/api/companies/profile",
    "/api/valuation",
    "/api/pulse",
    "/api/showcase",
    "/api/evaluation",
    "/api/evaluation/files",
}


def _is_public_cacheable_get(path: str) -> bool:
    if path in _PUBLIC_CACHE_EXACT:
        return True
    return path.startswith((
        "/api/countries/",
        "/api/deals/",
        "/api/investors/",
        "/api/sectors/",
        "/api/evaluation/files/",
    ))


@app.middleware("http")
async def cache_public_market_reads(request: Request, call_next):
    response = await call_next(request)
    if request.method == "GET" and response.status_code == 200 and _is_public_cacheable_get(request.url.path):
        response.headers.setdefault("Cache-Control", "public, s-maxage=60, stale-while-revalidate=300")
    return response


async def _refresh_outcome_stats(client: httpx.AsyncClient) -> None:
    """Live outcome counts and observations for calibration, refreshed at most hourly per instance."""
    from src.hosted_market import refresh_live
    await refresh_live(client)


@app.post("/api/analyse")
async def analyse(body: AnalyseBody, request: Request) -> dict:
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    from src import plans
    from src.hosted_market import per_client_daily
    await plans.use_ai(request)                      # one of the plan's monthly AI runs

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await _rpc(client, "start_run", {
            "secret": API_SECRET, "p_client_hash": _client_hash(request),
            "p_company": body.company, "p_ticker": body.ticker,
            "per_client_daily": await per_client_daily(request), "global_daily": GLOBAL_DAILY,
        })
    if resp.status_code != 200:
        message = resp.text
        if "client_limit" in message:
            from src import request_identity
            await plans.record(request_identity.account(request), "limit_ai_day")
            raise HTTPException(429, f"You have run {PER_VISITOR_DAILY} analyses today. The limit resets at 00:00 UTC; "
                                     "Pro has no daily limit.")
        if "global_limit" in message:
            raise HTTPException(429, "The service has reached today's capacity. Try again tomorrow.")
        log.error("start_run failed: %s %s", resp.status_code, message[:300])
        raise HTTPException(503, "The service is busy. Try again shortly.")
    run_id = int(resp.json())
    async with httpx.AsyncClient(timeout=10) as client:
        await _refresh_outcome_stats(client)

    from src.agents.graph import run_analysis
    from src.schemas.models import AnalysisRequest
    from src.utils.formatter import brief_to_markdown

    try:
        request_model = AnalysisRequest(company_name=body.company, ticker=body.ticker, country=body.country,
                                        lookback_days=body.lookback_days)
    except ValueError as e:
        async with httpx.AsyncClient(timeout=15) as client:
            await _rpc(client, "fail_run", {"secret": API_SECRET, "p_run_id": run_id})
        raise HTTPException(422, str(e).splitlines()[-1][:200])
    try:
        brief = await run_analysis(request_model, compliance_mode=body.compliance)
    except Exception:
        log.exception("analysis failed for %r", body.company)
        async with httpx.AsyncClient(timeout=15) as client:
            await _rpc(client, "fail_run", {"secret": API_SECRET, "p_run_id": run_id})
        raise HTTPException(502, "The analysis failed. The data sources may be unavailable; try again in a minute.")

    brief_json = json.loads(brief.model_dump_json())
    # Enrich the signal brief with the same company-profile data used by Companies.
    # Governance extraction and website crawling remain in their existing asynchronous workflow.
    try:
        from src.hosted_market import company as get_company_profile
        # Use the same cached profile route as the Companies workspace, including its
        # existing website-enrichment and governance hand-off.
        # Every parameter is passed: called directly, FastAPI's Query(...) defaults are not replaced by None.
        profile = await get_company_profile(
            name=body.company, ticker=body.ticker, country=body.country, cik=None, exchange=None, symbol=None,
        )
        if profile.get("governance_pending"):
            # Nothing stored yet: read the company's filing, site and annual report now, within a minute.
            from src.hosted_market import company_governance
            try:
                read = await asyncio.wait_for(company_governance(
                    name=body.company, ticker=body.ticker, country=body.country, cik=None, exchange=None,
                    symbol=None), timeout=60)
                if read.get("governance"):
                    profile = {**profile, "governance": read["governance"]}
                if read.get("web"):
                    profile = {**profile, "web": read["web"]}
            except Exception as exc:  # the brief goes ahead without it; the profile reads it later
                log.info("company read during brief skipped for %s: %s", body.company, exc)
        brief_json["company_intelligence"] = {
            "web": profile.get("web"),
            "identity": profile.get("identity"),
            "financials": profile.get("financials"),
            "financials_note": profile.get("financials_note"),
            "market": profile.get("market"),
            "multiples": profile.get("multiples"),
            "private_markets": profile.get("private_markets"),
            "valuation": profile.get("valuation"),
            "governance": profile.get("governance"),
            "sources": profile.get("sources") or [],
        }
    except Exception as exc:
        log.warning("company intelligence enrichment failed for %s: %s", body.company, exc)
        brief_json["company_intelligence"] = {
            "status": "unavailable",
            "coverage_note": "Company-profile enrichment was unavailable for this run; signal analysis remains available.",
        }
    brief_markdown = brief_to_markdown(brief)
    intelligence = brief_json.get("company_intelligence") or {}
    if intelligence.get("status") != "unavailable":
        private = intelligence.get("private_markets") or {}
        brief_markdown += "\n\n## Company intelligence context\n\n"
        brief_markdown += f"- **Profile sources:** {', '.join(intelligence.get('sources') or []) or 'None returned'}\n"
        brief_markdown += f"- **Private-market records:** {private.get('deal_count', 0)}\n"
        brief_markdown += f"- **Reported funding total:** {private.get('total_raised_usd') if private.get('total_raised_usd') is not None else 'Not disclosed'}\n"
        brief_markdown += f"- **Financial statements:** {'Available' if intelligence.get('financials') else 'Not available in this run'}\n"
        brief_markdown += "\n> Company-profile information is presented with its underlying source labels. Missing information is not evidence that an event or financial item does not exist.\n"
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await _rpc(client, "finish_run", {
                "secret": API_SECRET, "p_run_id": run_id,
                "p_company": brief.company_name, "p_ticker": body.ticker,
                "p_severity": brief_json.get("overall_severity"),
                "p_signal_count": len(brief.detected_signals),
                "p_llm_used": "LLM unavailable" not in (brief_json.get("analyst_model") or ""),
                "p_brief": brief_json, "p_markdown": brief_markdown,
            })
    except httpx.HTTPError as e:
        log.error("finish_run unreachable for %r: %r", body.company, e)
        raise HTTPException(502, "The brief was generated but could not be saved. Please run it again.")
    if resp.status_code != 200:
        log.error("finish_run failed: %s %s", resp.status_code, resp.text[:300])
        raise HTTPException(502, "The brief was generated but could not be saved.")
    return {
        "id": resp.json(), "company": brief.company_name, "ticker": body.ticker,
        "severity": brief_json.get("overall_severity"), "signal_count": len(brief.detected_signals),
    }


# ── Showcase: daily briefs on a fixed company list, for the public site ─────────

async def _showcase_one(company: str, ticker: str, market: str) -> dict:
    from src.agents.graph import run_analysis
    from src.engines import showcase
    from src.schemas.models import AnalysisRequest
    from src.utils.formatter import brief_to_markdown

    brief = await run_analysis(AnalysisRequest(company_name=company, ticker=ticker,
                                               lookback_days=showcase.LOOKBACK_DAYS))
    brief_json = json.loads(brief.model_dump_json())
    summary = showcase.summarise(brief_json, market=market)
    async with httpx.AsyncClient(timeout=30) as client:
        r = await _rpc(client, "save_showcase", {
            "secret": API_SECRET, "p_company": company, "p_ticker": ticker, "p_market": market,
            "p_summary": summary, "p_brief": brief_json, "p_markdown": brief_to_markdown(brief),
        })
    if r.status_code != 200:
        raise RuntimeError(f"save_showcase failed: {r.status_code} {r.text[:200]}")
    return {"company": company, "signals": summary["signal_count"], "severity": summary["severity"]}


@app.get("/api/cron/showcase")
async def cron_showcase(request: Request, shift: int = 0) -> dict:
    """Daily: run the pipeline on today's showcase companies (half the list, rotating)."""
    if not CRON_SECRET or request.headers.get("authorization") != f"Bearer {CRON_SECRET}":
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    import asyncio
    from src.engines import showcase

    async with httpx.AsyncClient(timeout=10) as client:
        await _refresh_outcome_stats(client)
    day = datetime.now(timezone.utc).date() + timedelta(days=shift)
    batch = showcase.todays_batch(day)
    sem = asyncio.Semaphore(2)

    async def run(c: tuple[str, str, str]) -> dict:
        async with sem:
            try:
                return await asyncio.wait_for(_showcase_one(*c), timeout=130)
            except Exception as e:
                log.warning("showcase run for %s failed: %r", c[0], e)
                return {"company": c[0], "error": type(e).__name__}

    return {"runs": await asyncio.gather(*(run(c) for c in batch))}


_showcase_cache: tuple[float, dict] | None = None


@app.get("/api/showcase")
async def get_showcase() -> dict:
    """The strongest recent showcase brief (hero) and the strongest from another company (example)."""
    global _showcase_cache
    # The showcase is refreshed once a day, and each cache miss reads up to three windows of it from the database
    # (the 60-day window is about 100 kB), so an hour in memory is plenty.
    if _showcase_cache and time.monotonic() - _showcase_cache[0] < 3600:
        return _showcase_cache[1]
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    from src.engines import showcase
    async with httpx.AsyncClient(timeout=15) as client:
        recent = []
        for days in (3, 14, 60):
            r = await _rpc(client, "recent_showcase", {"p_days": days})
            recent = r.json() if r.status_code == 200 else []
            if any(s.get("signal_count") for s in recent):
                break
    recent = showcase.freshest(showcase.latest_per_company(showcase.current_only(recent)))
    hero = showcase.pick(recent)
    others = [s for s in recent if hero and s.get("company") != hero.get("company") and s.get("created_at")]
    # The example is the strongest other company with findings, not merely the newest run (which can be empty).
    out = {"hero": hero, "example": showcase.pick(others),
           "companies": [{"company": c, "ticker": t, "market": m} for c, t, m in showcase.COMPANIES]}
    if hero:
        _showcase_cache = (time.monotonic(), out)
    return out



class MarketBriefBody(BaseModel):
    lookback_days: int = Field(30, ge=7, le=365)
    country: str | None = Field(None, max_length=3)
    sector: str | None = Field(None, max_length=60)
    deal_type: str | None = Field(None, max_length=60)
    audience: str = Field("Investment banking analyst", min_length=1, max_length=100)
    research_question: str | None = Field(None, max_length=500)
    parent_brief_id: str | None = Field(None, max_length=64)
    # Where the money comes from: deals with at least one investor, lender or buyer based in this country.
    investor_country: str | None = Field(None, max_length=40)

    @field_validator("country", "sector", "deal_type", "audience", "research_question", "parent_brief_id", "investor_country")
    @classmethod
    def market_brief_strip(cls, value: str | None) -> str | None:
        value = value.strip() if value else value
        return value or None


class NewsletterBody(BaseModel):
    source_brief_id: str = Field(..., min_length=1, max_length=64)
    briefing_type: str = Field("both", pattern="^(deal|advisory|both)$")
    selected_items: list[str] = Field(..., min_length=1, max_length=40)
    audience: str = Field("Investment banking analyst", min_length=1, max_length=100)
    instructions: str | None = Field(None, max_length=1000)

    @field_validator("source_brief_id", "audience", "instructions")
    @classmethod
    def newsletter_strip(cls, value: str | None) -> str | None:
        value = value.strip() if value else value
        return value or None


def _market_brief_markdown(report: dict) -> str:
    lines = [
        f"# {report['title']}", "",
        f"**Period:** {report['period_start']} to {report['period_end']}  ",
        f"**Generated:** {report['generated_at']}  ",
        f"**Scope:** {report['scope_label']}  ",
        f"**Audience:** {report['audience']}", "",
        "## Executive snapshot", "",
        f"- **{report['metrics']['transaction_count']}** dated transaction records in the selected window.",
        f"- **{report['metrics']['disclosed_value_count']}** records disclose an amount; disclosed value totals **{report['metrics']['disclosed_value_usd_label']}**.",
        f"- **{report['metrics']['countries_represented']}** countries represented in the records.", "",
        "> These figures describe records currently held by Deal Intelligence, not a complete census of all transactions. Undisclosed amounts are not estimated.", "",
        "## Key transactions", "",
    ]
    for d in report["key_transactions"]:
        parties = " — ".join(x for x in [d.get("buyer"), d.get("target"), d.get("seller")] if x)
        lines += [
            f"### {d.get('headline') or d.get('target') or 'Transaction'}",
            f"- **Date:** {d.get('announced') or 'Not dated'}",
            f"- **Type / stage:** {d.get('deal_type') or 'Unclassified'} / {d.get('stage') or 'Not stated'}",
            *([f"- **In brief:** {d['detail']['summary']}"] if (d.get("detail") or {}).get("summary") else []),
            f"- **Parties:** {parties or 'Not fully identified'}",
            f"- **Country / sector:** {', '.join(d.get('countries') or ([d.get('country')] if d.get('country') else [])) or 'Not identified'} / {d.get('sector') or 'Not classified'}",
            f"- **Disclosed amount:** {d.get('amount_usd_label') or 'Not disclosed'}",
            f"- **Evidence status:** {d.get('verification') or 'Unassessed'}; {d.get('independent_stories', 0)} independent story group(s)",
        ]
        for source in (d.get("sources") or [])[:3]:
            if source.get("url"):
                lines.append(f"- **Source:** [{source.get('publisher') or source.get('title') or 'Open source'}]({source['url']})")
        lines.append("")
    lines += ["## Analytical readout", ""]
    lines += [f"- {x}" for x in report.get("analytical_readout", [])] or ["- No additional analytical readout is available."]
    lines += ["", "## Investor and counterparty activity", ""]
    for investor in report.get("investor_activity", []):
        lines.append(f"- **{investor['name']}** — appears in {investor['transaction_count']} selected record(s)")
    if not report.get("investor_activity"):
        lines.append("- No investor, lender or acquirer parties were resolved in the selected records.")
    lines += ["", "## Monthly transaction activity", ""]
    for month in report.get("monthly_activity", []):
        lines.append(f"- **{month['month']}** — {month['transaction_count']} record(s)")
    if not report.get("monthly_activity"):
        lines.append("- No dated monthly observations available.")
    lines += ["", "## Observed patterns", ""]
    lines += [f"- {x}" for x in report["observed_patterns"]] or ["- The current filtered sample is too small to support a meaningful pattern."]
    lines += ["", "## Potential advisory research leads", ""]
    for signal in report["advisory_signals"]:
        lines.append(f"- **{signal['title']}** — {signal['rationale']}")
        lines.append(f"  - Evidence in this sample: {signal['evidence_count']} transaction record(s). This is a research lead, not evidence of an active mandate.")
        for source in signal["evidence"][:2]:
            if source.get("url"):
                lines.append(f"  - [{source.get('headline') or 'Supporting transaction'}]({source['url']})")
    if not report["advisory_signals"]:
        lines.append("- The current sample does not support a sufficiently repeated pattern to generate a research lead.")
    lines += ["", "## Comparable activity", ""]
    for item in report["comparables"]:
        lines.append(f"- **{item.get('headline') or item.get('target') or 'Transaction'}** — {item.get('announced') or 'date unknown'}; {item.get('deal_type') or 'type unknown'}; {item.get('amount_usd_label') or 'amount undisclosed'}.")
    if not report["comparables"]:
        lines.append("- No comparable records met the current similarity criteria.")
    lines += ["", "## Method and limitations", "", report["methodology"], "", report["coverage_note"], ""]
    web_research = report.get("web_research") or {}
    lines += ["", "## Hybrid web research", ""]
    if web_research.get("answer"):
        lines += [f"**Synthesis mode:** {web_research.get('mode', 'unknown')}"
                  + (f" · {web_research['model']}" if web_research.get("model") else ""), "",
                  web_research["answer"], ""]
        if web_research.get("validation"):
            validation = web_research["validation"]
            lines.append(f"**Citation check:** {validation.get('grounded_share', 0):.0%} grounded sentences; "
                         f"{validation.get('invalid_citations_removed', 0)} invalid citation(s) removed.")
            lines.append("")
    else:
        lines += ["Live web search did not return enough evidence for a narrative synthesis. The database-backed "
                  "transaction analysis above remains available; no external facts have been inferred.", ""]
    lines += ["### Retrieved web and database evidence", ""]
    evidence = web_research.get("evidence") or []
    for item in evidence:
        url = item.get("url")
        citation = f"[{item.get('n')}]"
        title = item.get("title") or "Evidence item"
        details = " · ".join(str(x) for x in (item.get("source"), item.get("date"), item.get("kind")) if x)
        lines.append(f"- {citation} " + (f"[{title}]({url})" if url else title)
                     + (f" — {details}" if details else ""))
    if not evidence:
        lines.append("- No additional live web evidence was returned for this query.")
    lines.append("")
    return "\n".join(lines)


@app.get("/api/market-briefs")
async def list_market_briefs() -> dict:
    """Return a small public index of market briefs, never company-analysis history."""
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await _rpc(client, "list_market_briefs", {"p_limit": 20})
    if resp.status_code != 200:
        log.error("list_market_briefs failed: %s %s", resp.status_code, resp.text[:300])
        raise HTTPException(502, "Could not load recent market briefs.")
    rows = resp.json() or []
    return {"briefs": rows}


@app.post("/api/market-briefs")
async def create_market_brief(body: MarketBriefBody, request: Request) -> dict:
    """Build and persist a public, source-linked market brief from the existing deal store."""
    if not _configured():
        raise HTTPException(503, "The API is not configured for saving market briefs.")
    from src import plans
    await plans.use_ai(request)
    from src.hosted_market import deals as market_deals, events as market_events, _country_or_404, _reserve, _finish
    from src.engines import deals as deals_engine, provenance
    from src.data import africa_countries as ac
    from src.engines import brief_detail

    today = datetime.now(timezone.utc).date()
    start = today - timedelta(days=body.lookback_days - 1)
    country_code = None
    country_name = None
    if body.country:
        country_obj = _country_or_404(body.country.upper())
        country_code, country_name = country_obj.iso2, country_obj.name
    from src.engines import investor_origin
    from src.hosted_market import investor_homes
    investor_origin.use_homes(await investor_homes())
    investor_code = investor_origin.country_code(body.investor_country) if body.investor_country else None
    if body.investor_country and not investor_code:
        raise HTTPException(422, "Choose an investor home country from the list.")
    investor_name = investor_origin.country_name(investor_code)
    # A brief runs live research and the language model, so it counts against the same daily allowance
    # as the Research page.
    run_id = await _reserve(request, f"[brief] {country_code or 'Africa'} {body.sector or ''} {body.deal_type or ''}")
    all_deals = market_deals()
    selected = deals_engine.search(
        all_deals, country=country_code, deal_type=body.deal_type,
        sector=body.sector, since=start.isoformat(),
        limit=max(len(all_deals), 1),
    )
    # Compare ISO date prefixes so same-day timestamps are not accidentally excluded
    # by a lexical comparison against a date-only upper bound.
    selected = [d for d in selected if d.get("announced") and start.isoformat() <= str(d["announced"])[:10] <= today.isoformat()]
    investor_coverage = None
    if investor_code:
        placed = [d for d in selected if investor_origin.deal_investor_countries(d)]
        investor_coverage = {"period_records": len(selected), "investor_country_known": len(placed)}
        selected = investor_origin.from_country(placed, investor_code)
    selected.sort(key=lambda d: d.get("announced") or "", reverse=True)
    disclosed = [float(d.get("amount_usd")) for d in selected if d.get("amount_usd") is not None and float(d.get("amount_usd") or 0) > 0]
    country_codes = set()
    for d in selected:
        for code in (d.get("countries") or []) + ([d.get("country")] if d.get("country") else []):
            resolved = ac.resolve(country=code)
            if resolved:
                country_codes.add(resolved.iso2)
    by_type: dict[str, int] = {}
    by_sector: dict[str, int] = {}
    by_country: dict[str, int] = {}
    for d in selected:
        kind = str(d.get("deal_type") or "unclassified")
        by_type[kind] = by_type.get(kind, 0) + 1
        sector_name = str(d.get("sector") or "unclassified")
        by_sector[sector_name] = by_sector.get(sector_name, 0) + 1
        resolved = ac.resolve(country=d.get("country")) if d.get("country") else None
        if resolved:
            by_country[resolved.name] = by_country.get(resolved.name, 0) + 1
    def top_labels(counts: dict[str, int], n: int = 3) -> str:
        return ", ".join(f"{name.replace('_', ' ')} ({count})" for name, count in sorted(counts.items(), key=lambda x: (-x[1], x[0]))[:n])
    patterns = []
    if by_type:
        patterns.append(f"Most represented transaction categories in this sample: {top_labels(by_type)}.")
    if by_sector:
        patterns.append(f"Most represented sectors in this sample: {top_labels(by_sector)}.")
    if by_country:
        patterns.append(f"Most represented countries in this sample: {top_labels(by_country)}.")
    if len(selected) < 5:
        patterns.append("The filtered sample contains fewer than five records; treat apparent concentrations as descriptive, not market-wide trends.")
    if not selected:
        patterns.append("No records in the current database match every selected filter and announcement-date constraint.")
    key_transactions = []
    for d in selected[:15]:
        independent = len(provenance.stories(d.get("sources") or []))
        amount = d.get("amount_usd")
        country_list = d.get("countries") or ([d.get("country")] if d.get("country") else [])
        key_transactions.append({
            **d,
            "amount_usd_label": (f"${float(amount):,.0f}" if amount is not None and float(amount) > 0 else None),
            "verification": "corroborated" if independent >= 2 else "single source",
            "independent_stories": independent,
            "countries": country_list,
            "detail": brief_detail.describe({**d, "countries": country_list}, lambda c: (ac.get(c).name if ac.get(c) else None)),
        })
    comparable_pool = []
    for d in selected[:5]:
        result = deals_engine.comparables(all_deals, sector=d.get("sector"), country=d.get("country"),
                                          deal_type=d.get("deal_type"), amount_usd=d.get("amount_usd"),
                                          exclude_id=d.get("id"), limit=3)
        for comparable in result.get("deals", []):
            if comparable.get("announced") and start.isoformat() <= comparable["announced"][:10] <= today.isoformat():
                comparable_pool.append(comparable)
    seen = set()
    comparables = []
    selected_ids = {d.get("id") for d in selected}
    for d in comparable_pool:
        if d.get("id") in seen or d.get("id") in selected_ids:
            continue
        seen.add(d.get("id"))
        amount = d.get("amount_usd")
        comparables.append({**d, "amount_usd_label": f"${float(amount):,.0f}" if amount is not None and float(amount) > 0 else None})
        if len(comparables) >= 8:
            break
    advisory_signals = []
    signal_specs = [
        ({"debt_financing"}, "Debt and refinancing activity", "Repeated debt-financing records may justify checking refinancing calendars, lender exposure and restructuring disclosures."),
        ({"acquisition", "merger"}, "Consolidation activity", "Repeated acquisition/merger records may justify mapping active buyers, potential targets and sector consolidation."),
        ({"fund_raise"}, "Fundraising activity", "Repeated fund-raise records may justify reviewing capital-raising momentum and investor allocation patterns."),
        ({"exit"}, "Exit and liquidity activity", "Repeated exit records may justify examining exit routes, buyer appetite and portfolio liquidity."),
        ({"equity_funding"}, "Equity funding activity", "Repeated equity-funding records may justify comparing active investors, funding stages and sector capital formation."),
    ]
    for kinds, title, rationale in signal_specs:
        evidence_rows = [d for d in selected if d.get("deal_type") in kinds]
        if len(evidence_rows) >= 2:
            advisory_signals.append({
                "title": title,
                "rationale": rationale,
                "evidence_count": len(evidence_rows),
                "evidence": [
                    {"headline": d.get("headline") or d.get("target"), "url": next((s.get("url") for s in (d.get("sources") or []) if s.get("url")), None)}
                    for d in evidence_rows[:5]
                ],
            })
    # Hybrid retrieval: use the same evidence-grounded research engine as the Research page.
    # It combines stored deal/event records with live news search, then asks the configured
    # LLM to synthesize only from numbered evidence and validates its citations.
    from src.engines import research as research_engine
    scope_parts = [
        country_name or "Africa",
        body.sector.replace("_", " ") if body.sector else "all sectors",
        body.deal_type.replace("_", " ") if body.deal_type else "all transaction types",
    ]
    if investor_name:        scope_parts.append(f"investors, lenders or buyers based in {investor_name}")
    focus = body.research_question or (
        "Summarize the latest material transactions, capital flows, notable market shifts, "
        "and implications for the selected audience."
    )
    research_question = (
        f"Research {'; '.join(scope_parts)} private-market transactions and M&A for the "
        f"last {body.lookback_days} days. "
        f"Audience: {body.audience}. Analyst focus: {focus}. "
        "Use hybrid research: compare the structured transaction database with live web/news results. "
        "Prioritize official company announcements, regulator/exchange filings, and reputable financial press. "
        "Separate confirmed reported facts from interpretation, identify conflicts and unknowns, and cite every material claim."
        + (" " + brief_detail.RETAIL_STYLE if brief_detail.is_retail(body.audience) else "")
    )
    try:
        web_research = await run_in_threadpool(
            research_engine.research, research_question, selected, market_events()
        )
    except Exception as exc:
        log.warning("market brief hybrid research failed: %s", exc)
        web_research = {
            "question": research_question,
            "answer": "",
            "mode": "unavailable",
            "model": None,
            "evidence": [],
            "validation": {"grounded_share": 0, "invalid_citations_removed": 0},
            "error": "Hybrid web research was unavailable during this run.",
        }
    await _finish(run_id)

    # Descriptive investor and time-series analysis from the selected transaction sample.
    from src.engines.investors import parties
    investor_counts: dict[str, int] = {}
    monthly_counts: dict[str, int] = {}
    for deal in selected:
        month = str(deal.get("announced") or "")[:7]
        if re.fullmatch(r"\d{4}-\d{2}", month):
            monthly_counts[month] = monthly_counts.get(month, 0) + 1
        for party_name, party_role in parties(deal):
            if party_role in ("investor", "lender", "acquirer"):
                investor_counts[party_name] = investor_counts.get(party_name, 0) + 1
    investor_activity = [
        {"name": name, "transaction_count": count}
        for name, count in sorted(investor_counts.items(), key=lambda item: (-item[1], item[0]))[:10]
    ]
    monthly_activity = [
        {"month": month, "transaction_count": count}
        for month, count in sorted(monthly_counts.items())
    ]
    analytical_readout = [
        f"The selected sample contains {len(selected)} dated transaction records; this is platform coverage, not a census of market activity."
    ]
    if selected:
        if investor_activity:
            analytical_readout.append(
                f"{investor_activity[0]['name']} appears in {investor_activity[0]['transaction_count']} selected record(s); party extraction can be incomplete and repeated appearances do not establish market share."
            )
        if len(selected) < 10:
            analytical_readout.append("The sample is small; apparent sector, country or investor concentration should be treated as descriptive rather than representative.")
        if len(disclosed) < len(selected):
            analytical_readout.append(
                f"{len(selected) - len(disclosed)} selected record(s) have no positive disclosed USD amount, so the disclosed-value total is incomplete."
            )
    else:
        analytical_readout.append("No matching transactions were found for the selected filters and period; no activity trend can be inferred.")
    update_comparison = None
    if body.parent_brief_id:
        try:
            uuid.UUID(body.parent_brief_id)
        except ValueError:
            raise HTTPException(422, "The previous brief identifier is invalid.")
        async with httpx.AsyncClient(timeout=15) as client:
            previous_response = await _rpc(client, "get_market_brief", {"p_id": body.parent_brief_id})
        previous_rows = previous_response.json() if previous_response.status_code == 200 else []
        if not previous_rows:
            raise HTTPException(404, "The previous brief could not be found.")
        previous_report = previous_rows[0].get("report") or {}
        previous_ids = {str(item.get("id")) for item in previous_report.get("key_transactions", []) if item.get("id")}
        new_records = [item for item in key_transactions if item.get("id") and str(item.get("id")) not in previous_ids]
        update_comparison = {
            "previous_brief_id": body.parent_brief_id,
            "previous_generated_at": previous_report.get("generated_at"),
            "previous_transaction_count": (previous_report.get("metrics") or {}).get("transaction_count", 0),
            "current_transaction_count": len(selected),
            "transaction_count_change": len(selected) - int((previous_report.get("metrics") or {}).get("transaction_count", 0)),
            "new_records": [
                {"headline": item.get("headline") or item.get("target") or "Transaction",
                 "announced": item.get("announced"), "url": next((source.get("url") for source in item.get("sources", []) if source.get("url")), None)}
                for item in new_records[:10]
            ],
            "new_record_count": len(new_records),
        }
    report = {
        "brief_type": "market_deals",
        "parent_brief_id": body.parent_brief_id,
        "update_comparison": update_comparison,
        "title": f"{country_name or 'Africa'} Deals & M&A Intelligence Brief" + (f": investors from {investor_name}" if investor_name else ""),
        "audience": body.audience,
        "plain_language": brief_detail.is_retail(body.audience),
        "glossary": [{"term": t, "meaning": m} for t, m in brief_detail.GLOSSARY] if brief_detail.is_retail(body.audience) else [],
        "research_question": focus,
        "period_start": start.isoformat(),
        "period_end": today.isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scope_label": f"{country_name or 'Africa'} · {body.sector.replace('_', ' ') if body.sector else 'All sectors'} · {body.deal_type.replace('_', ' ') if body.deal_type else 'All transaction types'}" + (f" · investors from {investor_name}" if investor_name else "") + f" · {body.lookback_days} days",
        "filters": {"lookback_days": body.lookback_days, "country": country_code, "sector": body.sector, "deal_type": body.deal_type,
                    "investor_country": investor_code},
        "investor_coverage": investor_coverage,
        "metrics": {
            "transaction_count": len(selected),
            "disclosed_value_count": len(disclosed),
            "disclosed_value_usd": round(sum(disclosed)),
            "disclosed_value_usd_label": f"${sum(disclosed):,.0f}" if disclosed else "not available",
            "countries_represented": len(country_codes),
            "by_type": by_type, "by_sector": by_sector, "by_country": by_country,
        },
        "key_transactions": key_transactions,
        "comparables": comparables,
        "investor_activity": investor_activity,
        "monthly_activity": monthly_activity,
        "analytical_readout": analytical_readout,
        "observed_patterns": patterns,
        "advisory_signals": advisory_signals,
        "web_research": web_research,
        "methodology": "Transactions are selected by the record's announcement date within the stated window, then filtered by country, sector and type. Amount totals include only positive disclosed/normalized USD amounts in the selected records. Comparable records are selected using the existing transparent sector/country/type/size similarity logic and then constrained to the same date window. Reported publication dates and transaction announcement dates are not interchangeable.",
        "coverage_note": "Coverage is limited to transactions discovered and retained by this product's sources and extraction pipeline. A missing record does not mean no transaction occurred. Syndicated copies are not treated as independent corroboration. Source counts indicate independent story groups where the provenance engine can resolve them; they do not certify every transaction field. This brief is a research aid, not a confirmation of mandates or investment advice."
        + (f" Investor home country: identified for {investor_coverage['investor_country_known']} of {investor_coverage['period_records']} "
           "records in the period, from the investor registry's head offices and how the headlines describe each party; "
           "international institutions such as IFC and the AfDB count for no country. Records whose investors could not be "
           "placed are left out, so the figures here are a floor." if investor_coverage else ""),
    }
    report["markdown"] = _market_brief_markdown(report)
    async with httpx.AsyncClient(timeout=20) as client:
        resp = await _rpc(client, "save_market_brief", {
            "secret": API_SECRET, "p_title": report["title"], "p_report": report, "p_markdown": report["markdown"],
        })
    if resp.status_code != 200:
        log.error("save_market_brief failed: %s %s", resp.status_code, resp.text[:300])
        raise HTTPException(502, "The report was generated but could not be saved.")
    return {"id": str(resp.json()), "title": report["title"], "transaction_count": len(selected), "period_start": report["period_start"], "period_end": report["period_end"]}


@app.get("/api/market-briefs/{brief_id}")
async def get_market_brief(brief_id: str) -> dict:
    try:
        uuid.UUID(brief_id)
    except ValueError:
        raise HTTPException(404, "Market brief not found.")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await _rpc(client, "get_market_brief", {"p_id": brief_id})
    rows = resp.json() if resp.status_code == 200 else []
    if not rows:
        raise HTTPException(404, "Market brief not found.")
    row = rows[0]
    return {"id": row["id"], "title": row["title"], "report": row["report"], "markdown": row["markdown"], "created_at": row["created_at"]}


@app.post("/api/market-briefs/newsletter")
async def create_market_newsletter(body: NewsletterBody, request: Request) -> dict:
    """Turn analyst-selected market-brief evidence into a saved deal/advisory newsletter."""
    from src.engines import brief_detail

    if not _configured():
        raise HTTPException(503, "The API is not configured for saving newsletters.")
    try:
        source_id = str(uuid.UUID(body.source_brief_id))
    except ValueError:
        raise HTTPException(404, "Source market brief not found.")

    async with httpx.AsyncClient(timeout=15) as client:
        resp = await _rpc(client, "get_market_brief", {"p_id": source_id})
    rows = resp.json() if resp.status_code == 200 else []
    if not rows:
        raise HTTPException(404, "Source market brief not found.")
    source_row = rows[0]
    source_report = source_row.get("report") or {}
    source_deals = source_report.get("key_transactions") or []
    web_evidence = (source_report.get("web_research") or {}).get("evidence") or []
    selected_deals = []
    selected_web = []
    for key in body.selected_items:
        try:
            kind, raw_index = key.split(":", 1)
            idx = int(raw_index)
        except (ValueError, AttributeError):
            continue
        if kind == "deal" and 0 <= idx < len(source_deals):
            selected_deals.append(source_deals[idx])
        elif kind == "web":
            item = next((item for item in web_evidence if str(item.get("n")) == str(raw_index)), None)
            if item:
                selected_web.append(item)
    # Deduplicate in the order selected by the analyst.
    seen_deals = set()
    selected_deals = [d for d in selected_deals if not (
        str(d.get("id") or d.get("headline") or d.get("target")) in seen_deals
        or seen_deals.add(str(d.get("id") or d.get("headline") or d.get("target")))
    )]
    seen_web = set()
    selected_web = [e for e in selected_web if not (
        str(e.get("url") or e.get("title")) in seen_web
        or seen_web.add(str(e.get("url") or e.get("title")))    )]
    if not selected_deals and not selected_web:
        raise HTTPException(422, "Select at least one valid deal or web evidence item.")

    from src.hosted_market import events as market_events, _reserve, _finish
    from src.engines import research as research_engine
    run_id = await _reserve(request, f"[newsletter] {source_id}")
    kind_label = {"deal": "Deal briefing newsletter", "advisory": "Advisory briefing newsletter", "both": "Deal and advisory briefing newsletter"}[body.briefing_type]
    chosen_context = []
    for idx, deal in enumerate(selected_deals, 1):
        chosen_context.append(
            f"SELECTED DEAL {idx}: {deal.get('headline') or deal.get('target') or 'Transaction'}; "
            f"date={deal.get('announced') or 'unknown'}; country={deal.get('country') or 'unknown'}; "
            f"sector={deal.get('sector') or 'unknown'}; type={deal.get('deal_type') or 'unknown'}; "
            f"amount={deal.get('amount_usd_label') or 'undisclosed'}; parties="
            f"{', '.join(str(deal.get(k)) for k in ('buyer', 'target', 'seller') if deal.get(k)) or 'unknown'}."
        )
    for idx, item in enumerate(selected_web, 1):
        chosen_context.append(
            f"SELECTED WEB EVIDENCE {idx}: {item.get('title') or 'Untitled source'}; "
            f"publisher={item.get('source') or 'unknown'}; date={item.get('date') or 'unknown'}; "
            f"URL={item.get('url') or 'not available'}; excerpt={str(item.get('text') or '')[:900]}"
        )
    instructions = body.instructions or "Write a clear, decision-useful briefing with no generic filler."
    prompt = (
        f"Create a professional {kind_label.lower()} based on the analyst-selected items below. "
        f"Audience: {body.audience}. Source brief: {source_row.get('title')}. "
        f"Scope: {source_report.get('scope_label') or 'not specified'}. "
        f"Period: {source_report.get('period_start') or 'unknown'} to {source_report.get('period_end') or 'unknown'}. "
        f"Analyst instructions: {instructions}.\n\n"
        "Write a polished, publication-quality financial intelligence newsletter in NORMAL PROSE, not Markdown. "
        "Put a compelling headline on its own line, then a concise executive-summary paragraph, followed by short titled sections "
        "on material transactions, market implications, advisory considerations where requested, and what to watch next. "
        "Use complete natural-language paragraphs with clear transitions. Do not use Markdown syntax, hash-prefixed headings, "
        "asterisk emphasis, Markdown tables, or Markdown bullet lists. If a short list is essential, write it as plain numbered "
        "sentences, not Markdown. "
        + (brief_detail.RETAIL_STYLE + " " if brief_detail.is_retail(body.audience) else "Keep the tone suitable for investment bankers, private equity and corporate strategy teams. ")
        + "Explain what matters and why; avoid generic filler and unsupported predictions. "
        "For advisory content, identify potential client needs and research angles only as hypotheses supported by evidence; "
        "never claim a company has an active mandate or fabricate client relationships. "
        "Separate reported facts from analysis, state when values are undisclosed, and do not infer missing figures. "
        "Cite factual claims with inline numbered citations like [1] only when those evidence items exist. Do not invent sources or citations. "
        "If evidence is thin or conflicting, say so explicitly. End with a concise conclusion and source-aware disclaimer.\n\n"
        + "\n".join(chosen_context)
    )
    try:
        research_result = await run_in_threadpool(
            research_engine.research, prompt, selected_deals, market_events()
        )
    except Exception:
        log.exception("market newsletter research failed")
        raise HTTPException(502, "The research service could not generate this newsletter. Please try again.")
    finally:
        await _finish(run_id)
    if research_result.get("mode") != "llm":
        raise HTTPException(502, "The language model was unavailable for this run, so no newsletter was saved. Please try again later.")
    answer = str(research_result.get("answer") or "").strip()
    # Present newsletter copy as readable prose, not Markdown source.
    answer = re.sub(r"(?m)^\s{0,3}#{1,6}\s+", "", answer)
    answer = re.sub(r"(?m)^\s*[-*+]\s+", "", answer)
    answer = re.sub(r"\*\*(.*?)\*\*", r"\1", answer)
    answer = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"\1", answer)
    answer = re.sub(r"`{1,3}", "", answer)
    answer = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"\1 (\2)", answer)
    answer = re.sub(r"(?m)^\s*\|?\s*:?-{3,}:?\s*(?:\|\s*:?-{3,}:?\s*)+\|?\s*$", "", answer)
    answer = re.sub(r"\n{3,}", "\n\n", answer).strip()
    research_result["answer"] = answer
    if not answer:
        raise HTTPException(502, "The research engine returned no briefing text. Try again with a different selection.")

    now = datetime.now(timezone.utc).isoformat()
    title_prefix = {
        "deal": "Deal Intelligence Newsletter",
        "advisory": "Advisory Intelligence Newsletter",
        "both": "Deal & Advisory Intelligence Newsletter",
    }[body.briefing_type]
    title = f"{title_prefix}: {source_report.get('scope_label') or 'Selected research'}"
    report = {
        **source_report,
        "brief_type": "research_newsletter",
        "newsletter_type": body.briefing_type,
        "title": title,
        "audience": body.audience,
        "generated_at": now,
        "parent_brief_id": source_id,
        "parent_brief_title": source_row.get("title"),
        "selected_deal_count": len(selected_deals),
        "selected_web_evidence_count": len(selected_web),
        "key_transactions": selected_deals,
        "comparables": [],
        "advisory_signals": source_report.get("advisory_signals", []) if body.briefing_type in ("advisory", "both") else [],
        "newsletter_instructions": body.instructions,
        "newsletter_selected_evidence": selected_web,
        "research_question": prompt,
        "web_research": research_result,
        "methodology": "Generated from analyst-selected records and evidence using hybrid database/live-web research and the configured LLM. Review source links and verify material claims before external distribution.",
        "coverage_note": "This is analyst-drafted newsletter copy, not investment, legal, tax, or transaction advice. Advisory opportunities are research hypotheses, not confirmed mandates.",
    }
    lines = [
        f"# {title}", "",
        f"**Audience:** {body.audience}  ",
        f"**Source brief:** [{source_row.get('title')}](/market-briefs/{source_id})  ",
        f"**Generated:** {now}  ",
        f"**Selected deal records:** {len(selected_deals)} · **Selected web evidence items:** {len(selected_web)}", "",
        "---", "", answer, "",
        "## Analyst-selected source trail", "",
    ]
    for item in selected_deals:
        lines.append(f"- **{item.get('headline') or item.get('target') or 'Transaction'}** — {item.get('announced') or 'date unknown'}; {item.get('country') or 'country unknown'}; {item.get('amount_usd_label') or 'amount undisclosed'}.")
        for source in (item.get("sources") or [])[:3]:
            if source.get("url"):
                lines.append(f"  - [{source.get('publisher') or source.get('title') or 'Source'}]({source['url']})")
    for item in selected_web:
        title_text = item.get("title") or "Web evidence"
        if item.get("url"):
            lines.append(f"- [{title_text}]({item['url']}) — {item.get('source') or 'publisher unknown'}; {item.get('date') or 'date unknown'}.")
        else:
            lines.append(f"- {title_text} — source URL unavailable.")
    lines += ["", "## Research engine evidence", ""]
    for item in (research_result.get("evidence") or []):
        url = item.get("url")
        label = item.get("title") or "Evidence"
        lines.append(f"- [{label}]({url})" if url else f"- {label}")
    lines += ["", "## Review note", "", report["coverage_note"], ""]
    markdown = "\n".join(lines)
    report["markdown"] = markdown
    async with httpx.AsyncClient(timeout=20) as client:
        saved = await _rpc(client, "save_market_brief", {
            "secret": API_SECRET, "p_title": title, "p_report": report, "p_markdown": markdown,
        })
    if saved.status_code != 200:
        log.error("save_market_brief newsletter failed: %s %s", saved.status_code, saved.text[:300])
        raise HTTPException(502, "The newsletter was generated but could not be saved. Please retry.")
    new_id = saved.json()
    return {"id": str(new_id), "title": title, "markdown": markdown, "mode": research_result.get("mode"), "evidence_count": len(research_result.get("evidence") or [])}


@app.get("/api/briefs/{brief_id}")
async def get_brief(brief_id: str) -> dict:
    try:
        uuid.UUID(brief_id)
    except ValueError:
        raise HTTPException(404, "Brief not found.")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await _rpc(client, "get_brief", {"p_id": brief_id})
    rows = resp.json() if resp.status_code == 200 else []
    if not rows:
        raise HTTPException(404, "Brief not found.")
    return rows[0]


def _label_brief(row: dict, today: date) -> tuple[int, list[dict], list[dict]]:
    """Outcomes for one stored brief's signals, plus ground truth for its company."""
    from src.engines.outcome_labeller import CONFIRMATION_WINDOW_DAYS, fetch_events, ground_truth, label_prediction
    from src.schemas.models import SignalType

    created = datetime.fromisoformat(row["created_at"].replace("Z", "+00:00")).astimezone(timezone.utc).date()
    stage = 2 if (today - created).days >= CONFIRMATION_WINDOW_DAYS + 5 else 1
    ticker = row.get("ticker")
    events = fetch_events(row["company"], ticker, created, today)
    outcomes = []
    for sig in (row.get("brief") or {}).get("detected_signals", []):
        alpha = sig.get("alpha_score") or {}
        try:
            signal_type = SignalType(sig["signal_type"])
        except (KeyError, ValueError):
            continue
        o = label_prediction(
            company_name=row["company"], ticker=ticker, signal_type=signal_type,
            severity=sig.get("severity", "low"), detection_date=created, alpha_score=alpha.get("score"),
            expected_direction=alpha.get("expected_direction"),
            expected_low=alpha.get("expected_magnitude_pct_low"),
            expected_high=alpha.get("expected_magnitude_pct_high"),
            events=events, today=today,
        )
        if o:
            outcomes.append(o)
    truth = ground_truth(row["company"], events, created, today) if events else []
    return stage, _one_outcome_per_signal(outcomes), truth


_SEVERITY_RANK = {"critical": 3, "high": 2, "medium": 1, "low": 0}


def _one_outcome_per_signal(outcomes: list[dict]) -> list[dict]:
    """A brief can carry the same signal type twice (two filings, two headlines), but outcomes are stored one per
    (brief, signal type), and a batch with two rows for the same key fails the whole upsert. Keep the stronger:
    higher severity, then higher alpha score, then the first seen."""
    def strength(o: dict) -> tuple:
        return (_SEVERITY_RANK.get(str(o.get("severity_at_detection") or "").lower(), -1),
                o.get("alpha_score_at_detection") or 0)
    best: dict[str, dict] = {}
    for o in outcomes:
        held = best.get(o.get("signal_type"))
        if held is None or strength(o) > strength(held):
            best[o.get("signal_type")] = o
    return list(best.values())

@app.get("/api/cron/label")
async def cron_label(request: Request) -> dict:
    """Daily: label due briefs (price reaction at 12+ days, confirmation at 95+)."""
    if not CRON_SECRET or request.headers.get("authorization") != f"Bearer {CRON_SECRET}":
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    deadline = time.monotonic() + 240
    today = datetime.now(timezone.utc).date()
    done = outcomes_written = 0
    from src.tools.african_prices import set_snapshot, snapshot_rows
    async with httpx.AsyncClient(timeout=30) as client:
        # 1. Snapshot today's NGX / NSE closes: the only way to build their price history.
        try:
            price_rows = await run_in_threadpool(snapshot_rows)
            r = await _rpc(client, "save_prices", {"secret": API_SECRET, "p_rows": price_rows})
            prices_saved = int(r.json()) if r.status_code == 200 else 0
        except Exception:
            log.exception("price snapshot failed")
            prices_saved = 0
        # 2. Price history for labelling African briefs.
        r = await _rpc(client, "get_prices", {"secret": API_SECRET, "p_since": (today - timedelta(days=140)).isoformat()})
        if r.status_code != 200:
            log.error("get_prices failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Could not load price history for daily outcome labelling.")
        set_snapshot(r.json())
        resp = await _rpc(client, "briefs_to_label", {"secret": API_SECRET, "max_n": 60})
        if resp.status_code != 200:
            log.error("briefs_to_label failed: %s %s", resp.status_code, resp.text[:300])
            raise HTTPException(502, "Could not load briefs due for daily outcome labelling.")
        rows = resp.json()
        label_errors = 0
        for row in rows:
            if time.monotonic() > deadline:
                break
            try:
                stage, outcomes, truth = await run_in_threadpool(_label_brief, row, today)
            except Exception:
                log.exception("labelling failed for brief %s", row.get("id"))
                continue
            r = await _rpc(client, "save_labels", {
                "secret": API_SECRET, "p_brief_id": row["id"], "p_stage": stage,
                "p_outcomes": outcomes, "p_events": truth,
            })
            if r.is_success:  # save_labels returns void, which PostgREST answers with 204 No Content
                done += 1
                outcomes_written += len(outcomes)
            else:
                label_errors += 1
                log.error("save_labels failed for brief %s: %s %s", row.get("id"), r.status_code, r.text[:300])
    set_snapshot(None)
    from src.hosted_market import refresh_live
    async with httpx.AsyncClient(timeout=30) as client:
        await refresh_live(client, force=True)
    if label_errors:
        raise HTTPException(502, f"Daily labelling only partially completed: {label_errors} label writes failed. The scheduled run must be retried.")
    return {"status": "ok", "refreshed_at": datetime.now(timezone.utc).isoformat(),
            "prices_saved": prices_saved, "due": len(rows), "labelled": done, "outcomes": outcomes_written}