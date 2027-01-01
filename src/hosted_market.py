"""
Hosted API routes for market data (mounted by api/index.py):

  GET  /api/countries                  54 countries with risk score and coverage tier
  GET  /api/countries/{code}           country risk, currency risk, coverage, deals, events
  GET  /api/currencies                 currency risk for every currency
  GET  /api/coverage                   coverage and verification matrix
  GET  /api/deals                      deal search (q, country, type, sector, investor, since, until, min_usd)
  GET  /api/deals/{id}
  GET  /api/comparables                comparable deals (deal_id, or sector/country/type/amount_usd)
  GET  /api/investors                  leaderboard (role, kind)
  GET  /api/investors/{name}           investor profile
  GET  /api/funds                      fund raises and closes with LPs
  GET  /api/events                     corporate events (country, type, since, q)
  GET  /api/sectors/{sector}/risk      sector risk (country)
  GET  /api/companies/profile          company profile and financial statements (name, ticker, country, cik)
  GET  /api/valuation                  valuation view for a company
  GET  /api/valuation/cost-of-equity   country cost of equity (dollar and local currency) with its build-up
  POST /api/valuation/evidence         each valuation input checked against exchange data, the filing and the source
  GET  /api/valuation/model/seed       financial model inputs drafted from a company profile
  POST /api/valuation/model            three-statement model, WACC, DCF, scenarios, simulation, comparables, LBO
  POST /api/valuation/model/xlsx       the model as an Excel workbook with live formulas (Pro and Team)
  POST /api/research                   source-grounded AI answer (rate-limited)
  POST /api/reports/country/{code}     country research report (rate-limited)
  POST /api/reports/sector/{sector}    sector research report (rate-limited)
  POST /api/watchlists                 create a watchlist; GET/DELETE /api/watchlists/{id}
  GET  /api/watchlists/{id}/feed.xml   RSS of matched events and deals
  GET  /api/evaluation                 historical backtest and live outcome statistics
  GET  /api/pulse                      live market summary for the site (deal flow, events, measured rates)
  GET  /api/markets/overview           exchange tiles, movers, most traded, sectors, currencies (16 exchanges)
  GET  /api/markets/{ngx|nse|jse|egx|bvc|brvm|bvmt|sem|gse}/week     week in review: index, movers, sectors, deals on listed companies
  GET  /api/cron/ngx-week-digest       emails the owner the NGX week in review and official sector closes (Mondays)
  GET  /api/markets/ngx/indices        NGX's official index closes (five sector indices and others), from its Daily Official List
  GET  /api/markets/country/{iso2}     one country's exchanges: index, freshness, calculated sector view, movers
  GET  /api/markets/screener           shares across every exchange (exchange, sector, min_mcap_usd, q, sort)
  GET  /api/markets/search             listed shares matching a name or ticker
  GET  /api/markets/quote              one listing's latest quote (exchange, symbol)
  GET  /api/companies/directory        every company: listed shares and private companies (q, kind, country, sector)
  POST /api/markets/prices             latest closes for a list of holdings, and dollar rates
  GET  /api/cron/ingest                scheduled rolling feed -> deals and events, webhooks
  GET  /api/cron/market-snapshot       scheduled daily quotes, indices and FX
  GET  /api/cron/market-intraday       delayed intraday quotes during trading hours (JSE, NGX)
  GET  /api/cron/market-instruments    ETFs, Treasury bills, bonds, policy and deposit rates, unlisted funds
"""
from __future__ import annotations

import ipaddress
import json
import logging
import os
import base64
import binascii
import re
import socket
import statistics
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Annotated, Literal, Optional
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Body, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import Response
from pydantic import BaseModel, Field, field_validator

from src.data import africa_countries as ac
from src.engines import company_profile, country_profile, coverage, country_risk, deals as deals_mod, investors, market_risk
from src.engines import research as research_mod, watch, official_sources, email_alerts, chat_formats
from src.engines import document_forensics

log = logging.getLogger("deal_intel.market")
router = APIRouter()

# Stored secrets sometimes carry a trailing newline or space (pasted into GitHub or Vercel); the database compares the
# secret exactly, so every reader trims them here rather than each script on its own.
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
API_SECRET = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
CRON_SECRET = os.environ.get("CRON_SECRET", "")
# Briefs, research answers and reports each run for up to a few minutes and call the language model, so their
# daily caps keep the hosting within its free allowance even if someone scripts requests: 15 per visitor and
# 100 for everyone together (real use is a few a day). Raise them with the environment variables when needed.
PER_VISITOR_DAILY = int(os.environ.get("DEAL_INTEL_PER_VISITOR_DAILY", "15"))
GLOBAL_DAILY = int(os.environ.get("DEAL_INTEL_GLOBAL_DAILY", "100"))
APP_URL = os.environ.get("DEAL_INTEL_APP_URL", "").rstrip("/")
from src.engines.historical_backtest import SUMMARY_PATH as _BACKTEST_SUMMARY  # noqa: E402


def configure_worker_runtime() -> None:
    """Refresh import-time configuration from Cloudflare Worker bindings per request."""
    global SUPABASE_URL, SUPABASE_KEY, API_SECRET, CRON_SECRET
    global PER_VISITOR_DAILY, GLOBAL_DAILY, APP_URL
    SUPABASE_URL = os.environ.get("SUPABASE_URL", "").strip().rstrip("/")
    SUPABASE_KEY = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    API_SECRET = os.environ.get("DEAL_INTEL_API_SECRET", "").strip()
    CRON_SECRET = os.environ.get("CRON_SECRET", "")
    PER_VISITOR_DAILY = int(os.environ.get("DEAL_INTEL_PER_VISITOR_DAILY", "15"))
    GLOBAL_DAILY = int(os.environ.get("DEAL_INTEL_GLOBAL_DAILY", "100"))
    APP_URL = os.environ.get("DEAL_INTEL_APP_URL", "").rstrip("/")


def _configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_KEY and API_SECRET)


def _authorized_cron(request: Request) -> bool:
    authorization = request.headers.get("authorization", "")
    if CRON_SECRET and authorization == f"Bearer {CRON_SECRET}":
        return True
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        return False
    try:
        import jwt
        from jwt import PyJWKClient
        client = PyJWKClient("https://token.actions.githubusercontent.com/.well-known/jwks")
        key = client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience="deal-intelligence-api", issuer="https://token.actions.githubusercontent.com")
        workflow_paths = {
            ".github/workflows/live-deal-ingestion.yml",
            ".github/workflows/historical-backfill.yml",
            ".github/workflows/review-labels-import.yml",
            ".github/workflows/enrich-round-investors.yml",
            ".github/workflows/market-snapshot.yml",
            ".github/workflows/market-intraday.yml",
            ".github/workflows/market-instruments.yml",
        }
        main_workflows = {
            f"HenryMorganDibie/deal-intelligence-agent/{path}@refs/heads/main"
            for path in workflow_paths
        }
        is_main_schedule_or_dispatch = (
            claims.get("ref") == "refs/heads/main"
            and claims.get("workflow_ref") in main_workflows
        )
        return (
            claims.get("repository") == "HenryMorganDibie/deal-intelligence-agent"
            and is_main_schedule_or_dispatch
        )
    except Exception as exc:
        log.info("Cron OIDC token rejected: %s", type(exc).__name__)
        return False



def _headers() -> dict[str, str]:
    return {"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Content-Type": "application/json"}


_sync_client: Optional[httpx.Client] = None
_sync_client_lock = threading.Lock()


def _shared_sync_client() -> httpx.Client:
    """One keep-alive client for every synchronous database call. A bare httpx.post opens a new connection, and so a
    new TLS handshake, per call; the database is an ocean away from the API host, so each handshake costs several
    round trips on top of the request itself. Reusing connections pays that once."""
    global _sync_client
    with _sync_client_lock:
        if _sync_client is None or _sync_client.is_closed:
            _sync_client = httpx.Client(limits=httpx.Limits(max_keepalive_connections=8, keepalive_expiry=30.0))
        return _sync_client


def _rpc_sync(fn: str, args: dict, timeout: float = 30) -> httpx.Response:
    return _shared_sync_client().post(f"{SUPABASE_URL}/rest/v1/rpc/{fn}", headers=_headers(),
                                      json={"secret": API_SECRET, **args}, timeout=timeout)


async def _rpc(client: httpx.AsyncClient, fn: str, args: dict) -> httpx.Response:
    return await client.post(f"{SUPABASE_URL}/rest/v1/rpc/{fn}", headers=_headers(), json={"secret": API_SECRET, **args})


_behavioral_interest_cache: tuple[float, dict[str, float]] | None = None


def _behavioral_interest_scores_from_stats(stats: dict) -> dict[str, float]:
    """Build conservative, smoothed interest scores; engagement never means factual verification."""
    scores: dict[str, float] = {}
    rows = stats.get("top_deals", []) if isinstance(stats, dict) else []
    if not isinstance(rows, list):
        return scores
    for row in rows:
        if not isinstance(row, dict):
            continue
        deal_id = str(row.get("deal_id") or "")
        try:
            impressions = max(0, int(row.get("impressions", 0)))
            unique_impression_visitors = max(0, int(row.get("unique_impression_visitors", 0)))
            unique_openers = max(0, int(row.get("unique_openers", 0)))
            int(row.get("opens", 0))  # a malformed row is skipped even though raw opens do not score
        except (TypeError, ValueError):
            continue
        # Require a small independent audience before engagement can influence ranking.
        if not deal_id or impressions < 5 or unique_impression_visitors < 3 or unique_openers < 2:
            continue
        # Use distinct visitors/openers so repeat clicks cannot masquerade as
        # independent votes; smoothing dampens small-audience CTR spikes.
        posterior_ctr = (min(unique_openers, unique_impression_visitors) + 1.0) / (unique_impression_visitors + 20.0)
        scores[deal_id] = min(1.0, posterior_ctr / 0.20)
    return scores


def _rerank_with_behavioral_interest(items: list[dict], interest: dict[str, float]) -> list[dict]:
    """Apply at most a 3% tie-breaking-style adjustment to existing relevance order."""
    if len(items) < 2 or not interest:
        return items
    denominator = max(1, len(items) - 1)
    ranked = sorted(
        enumerate(items),
        key=lambda pair: (
            0.97 * (1.0 - pair[0] / denominator)
            + 0.03 * interest.get(str(pair[1].get("id") or ""), 0.0),
            -pair[0],
        ),
        reverse=True,
    )
    return [item for _, item in ranked]


def _behavioral_interest_scores() -> dict[str, float]:
    """Read cached aggregate engagement through the existing Supabase RPC; fail open."""
    global _behavioral_interest_cache
    if not _configured():
        return {}
    now = time.monotonic()
    if _behavioral_interest_cache and now - _behavioral_interest_cache[0] < 300:
        return _behavioral_interest_cache[1]
    try:
        response = _rpc_sync("behavioral_signal_stats", {"p_days": 30}, timeout=4)
        if response.status_code != 200:
            raise RuntimeError(f"behavioural stats returned HTTP {response.status_code}")
        scores = _behavioral_interest_scores_from_stats(response.json())
        _behavioral_interest_cache = (now, scores)
        return scores
    except (httpx.HTTPError, ValueError, RuntimeError, TypeError) as exc:
        log.info("Behavioural ranking signals unavailable; retaining baseline order (%s)", type(exc).__name__)
        return {}


def _client_hash(request: Request) -> str:
    import hashlib
    from src.request_identity import caller_ip
    return hashlib.sha256(f"{API_SECRET}:{caller_ip(request)}".encode()).hexdigest()[:32]


# ── Data store (Supabase when configured, local files otherwise), cached per instance ──

_TTL = 900  # Reduce repeated full-history RPC reads that can time out under load.
_cache: dict[str, tuple[float, list]] = {}


# Earliest month the store keeps and the product shows; backfills may reach back this far.
HISTORY_START = date(2010, 1, 1)


_RPC_PAGE_SIZE = 500
_RPC_MAX_PAGES = 100  # Safety stop: at most 50,000 records per full refresh.


def _load_rpc_pages(kind: str, since: str, visible: bool = False, version: Optional[str] = None) -> list[dict]:
    """Load complete history with bounded keyset pages and a fixed ID upper bound. `visible` leaves out merged
    duplicates and excluded records in the database, so they are never downloaded. With a store `version`, visible
    pages come through the CDN (src/visible_cdn.py)."""
    from src import visible_cdn
    function = "list_visible_page" if visible else ("list_deals_page" if kind == "deals" else "list_events_page")
    via_cdn = bool(visible and version and visible_cdn.base() and API_SECRET)
    rows: list[dict] = []
    after_id: str | None = None
    max_id: str | None = None
    for page in range(_RPC_MAX_PAGES):
        args = {
            **({"p_kind": kind} if visible else {}),
            "p_since": since,
            "p_limit": _RPC_PAGE_SIZE,
            "p_after_id": after_id,
            "p_max_id": max_id,
        }
        response = visible_cdn.fetch(API_SECRET, kind, version, args) if via_cdn else _rpc_sync(function, args)
        if response.status_code != 200:
            log.error("loading %s page %s failed: status=%s body=%s",
                      kind, page, response.status_code, response.text[:300])
            raise RuntimeError(f"{kind} page {page} returned HTTP {response.status_code}")
        payload = response.json()
        if not isinstance(payload, dict) or not isinstance(payload.get("rows"), list):
            raise ValueError(f"{kind} page {page} did not return a paginated object")
        page_max_id = payload.get("max_id")
        if page == 0:
            if page_max_id is not None and not isinstance(page_max_id, str):
                raise ValueError(f"{kind} page {page} returned an invalid max_id")
            max_id = page_max_id
        elif page_max_id != max_id:
            raise ValueError(f"{kind} page {page} changed the pagination upper bound")
        batch = payload["rows"]
        rows.extend(batch)
        if len(batch) < _RPC_PAGE_SIZE:
            date_key = "announced" if kind == "deals" else "day"
            # Preserve the API's historical newest-first ordering after fetching by stable ID.
            rows.sort(key=lambda row: (row.get(date_key) is not None, row.get(date_key) or ""), reverse=True)
            return rows
        last_id = batch[-1].get("id")
        if not isinstance(last_id, str) or (after_id is not None and last_id <= after_id):
            raise ValueError(f"{kind} page {page} did not advance the pagination cursor")
        after_id = last_id
    raise RuntimeError(f"{kind} exceeded the {_RPC_MAX_PAGES}-page safety limit")


# Database egress: a full history download is about 3.7 MB compressed, while the data changes only when ingestion
# runs. A loaded copy is kept and, every _TTL seconds, checked against store_version() (a few hundred bytes); only
# rows changed since are then downloaded. A full reload happens on a cold start, when the counts cannot be
# reconciled, and at least once a day as a safety net.
_FULL_RELOAD_AFTER = 86400
_versions: dict[str, dict] = {}         # kind -> {"count", "changed"} as of the loaded copy
_full_loaded_at: dict[str, float] = {}
_full_loaded_wall: dict[str, float] = {}   # the same instants as wall-clock time, so a copy kept on disk can be aged

# A copy of each loaded store is kept on disk (a volume that outlives the container) so a restart or a deploy starts
# from it and downloads only what changed, instead of reading the whole history again. Unset: no disk copy.
_DISK_DIR = os.environ.get("DEAL_INTEL_STORE_CACHE_DIR", "").strip()


def _disk_file(key: str) -> Path:
    return Path(_DISK_DIR) / (re.sub(r"[^a-z0-9]+", "_", key.lower()) + ".json.gz")


def _save_disk(key: str) -> None:
    """Write the cached rows for `key` with the version they match; a failure never affects serving."""
    hit = _cache.get(key)
    if not _DISK_DIR or not hit or key not in _versions:
        return
    try:
        import gzip
        path = _disk_file(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with gzip.open(tmp, "wt", encoding="utf-8", compresslevel=3) as fh:
            json.dump({"full_loaded_wall": _full_loaded_wall.get(key, time.time()), "version": _versions[key],
                       "rows": hit[1]}, fh, separators=(",", ":"))
        tmp.replace(path)
    except (OSError, TypeError, ValueError) as e:
        log.warning("could not keep a disk copy of %s: %s", key, e)


def _seed_from_disk(key: str) -> Optional[list[dict]]:
    """Rows kept on disk by an earlier process, when younger than the daily full reload; their version is restored so
    only the changes since are downloaded. None when there is no usable copy."""
    if not _DISK_DIR or not _configured():
        return None
    try:
        import gzip
        with gzip.open(_disk_file(key), "rt", encoding="utf-8") as fh:
            saved = json.load(fh)
        rows, version, loaded = saved.get("rows"), saved.get("version"), saved.get("full_loaded_wall")
        if not isinstance(rows, list) or not isinstance(version, dict) or not isinstance(loaded, (int, float)):
            return None
        age = time.time() - loaded
        if age < 0 or age > _FULL_RELOAD_AFTER:
            return None
    except (OSError, ValueError, EOFError):
        return None
    _versions[key] = version
    _full_loaded_wall[key] = loaded
    _full_loaded_at[key] = time.monotonic() - age
    log.info("%s restored from the disk copy (%d rows, %.0f minutes old)", key, len(rows), age / 60)
    return rows


def _store_version() -> dict:
    r = _rpc_sync("store_version", {"p_since": HISTORY_START.isoformat()}, 15)
    r.raise_for_status()
    data = r.json()
    if not isinstance(data, dict):
        raise ValueError("store_version returned no object")
    return data


def _sort_rows(kind: str, rows: list[dict]) -> list[dict]:
    date_key = "announced" if kind == "deals" else "day"
    rows.sort(key=lambda row: (row.get(date_key) is not None, row.get(date_key) or ""), reverse=True)
    return rows


def _refresh_changed(kind: str, rows: list[dict], key: Optional[str] = None, visible: bool = False) -> Optional[list[dict]]:
    """The cached rows brought up to date with only the rows changed since, or None when a full reload is due.
    For a visible-only copy, a row that became hidden (merged or excluded) is dropped."""
    key = key or kind
    before = _versions.get(key)
    if not before or time.monotonic() - _full_loaded_at.get(key, 0) > _FULL_RELOAD_AFTER:
        return None
    now = (_store_version().get(kind) or {})
    # Incremental row feeds cannot represent hard deletions: the deleted ID is no longer returned. A smaller count
    # therefore needs a fresh page set. A larger one is new rows, which the change feed carries (checked below); a
    # deletion that coincides with additions is caught by the daily full reload.
    added = (now.get("count") or 0) - (before.get("count") or 0)
    if visible and added < 0:
        return None
    if now.get("count") == before.get("count") and now.get("changed") == before.get("changed"):
        return rows                                     # nothing changed: no download at all
    if not before.get("changed"):
        return None
    r = _rpc_sync("list_changed_rows", {"p_kind": kind, "p_since": HISTORY_START.isoformat(),
                                        "p_changed_after": before["changed"], "p_limit": 2000}, 30)
    r.raise_for_status()
    payload = r.json()
    changed = payload.get("rows") if isinstance(payload, dict) else None
    if not isinstance(changed, list) or len(changed) >= int(payload.get("limit") or 2000):
        return None                                     # too many changes to patch: reload everything
    if visible and len(changed) < added:
        return None                                     # fewer changed rows than new ones: something is missing
    by_id = {row.get("id"): row for row in rows}
    for row in changed:
        if isinstance(row, dict) and row.get("id"):
            if visible and not deals_mod.is_visible(row):
                by_id.pop(row["id"], None)
            else:
                by_id[row["id"]] = row
    merged = list(by_id.values())
    if not visible and len(merged) != now.get("count"):
        return None                                     # rows were removed: reload everything
    _versions[key] = now
    log.info("%s refreshed with %d changed rows instead of a full reload", kind, len(changed))
    return _sort_rows(kind, merged)


def _load(kind: str) -> list[dict]:
    hit = _cache.get(kind)
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    if not hit and (seeded := _seed_from_disk(kind)) is not None:
        hit = (time.monotonic() - _TTL - 1, seeded)         # due a check against the store version right away
    rows: list[dict] = []
    if _configured() and hit:
        try:
            refreshed = _refresh_changed(kind, hit[1])
        except (httpx.HTTPError, ValueError, RuntimeError, TypeError) as e:
            log.warning("incremental refresh of %s failed, reloading in full: %s", kind, e)
            refreshed = None
        if refreshed is not None:
            _cache[kind] = (time.monotonic(), refreshed)
            _save_disk(kind)
            return refreshed
    if _configured():
        since = HISTORY_START.isoformat()
        try:
            try:                                        # the version before paging, so no change slips between
                version = _store_version().get(kind)
            except (httpx.HTTPError, ValueError) as e:
                log.warning("store_version unavailable: %s", e)
                version = None
            rows = _load_rpc_pages(kind, since)
            if version:
                _versions[kind] = version
                _full_loaded_at[kind] = time.monotonic()
                _full_loaded_wall[kind] = time.time()
        except (httpx.HTTPError, ValueError, RuntimeError) as e:
            log.error("loading %s failed: %s", kind, e)
            if hit:
                return hit[1]
            raise HTTPException(503, f"Market data store is unavailable for {kind}.")
    else:
        if kind == "deals":
            rows = list(deals_mod.load_deals().values())
        else:
            from src.utils.paths import DATA_DIR
            from src.utils.storage import load_json
            rows = load_json(DATA_DIR / "events.json", list)
    _cache[kind] = (time.monotonic(), rows)
    _save_disk(kind)
    return rows


def _patch_day_pages(kind: str, rows: list[dict], watermark: str) -> Optional[list[dict]]:
    """Day-keyed CDN pages brought up to date with every row changed since midnight (UTC), or None when there are
    too many to patch. Rows that became hidden are dropped."""
    r = _rpc_sync("list_changed_rows", {"p_kind": kind, "p_since": HISTORY_START.isoformat(),
                                        "p_changed_after": watermark, "p_limit": 2000}, 30)
    r.raise_for_status()
    payload = r.json()
    changed = payload.get("rows") if isinstance(payload, dict) else None
    if not isinstance(changed, list) or len(changed) >= int(payload.get("limit") or 2000):
        return None
    by_id = {row.get("id"): row for row in rows}
    for row in changed:
        if isinstance(row, dict) and row.get("id"):
            if deals_mod.is_visible(row):
                by_id[row["id"]] = row
            else:
                by_id.pop(row["id"], None)
    return _sort_rows(kind, list(by_id.values()))


def _load_visible(kind: str) -> list[dict]:
    """The rows the product can show (not merged, not excluded), for serving pages. The database filters them, so a
    cold instance downloads about a third less; ingestion keeps using _load, which reads every row. An instance that
    already holds the full copy (a scheduled job) filters it instead of downloading again."""
    if not _configured():
        return [r for r in _load(kind) if deals_mod.is_visible(r)]
    full = _cache.get(kind)
    if full and time.monotonic() - full[0] < _TTL:
        return [r for r in full[1] if deals_mod.is_visible(r)]
    key = f"{kind}:visible"
    hit = _cache.get(key)
    if hit and time.monotonic() - hit[0] < _TTL:
        return hit[1]
    if not hit and (seeded := _seed_from_disk(key)) is not None:
        hit = (time.monotonic() - _TTL - 1, seeded)
    if hit:
        try:
            refreshed = _refresh_changed(kind, hit[1], key=key, visible=True)
        except (httpx.HTTPError, ValueError, RuntimeError, TypeError) as e:
            log.warning("incremental refresh of visible %s failed, reloading: %s", kind, e)
            refreshed = None
        if refreshed is not None:
            _cache[key] = (time.monotonic(), refreshed)
            _save_disk(key)
            return refreshed
    try:
        try:
            version = _store_version().get(kind)
        except (httpx.HTTPError, ValueError) as e:
            log.warning("store_version unavailable: %s", e)
            version = None
        from src import visible_cdn
        rows = None
        if visible_cdn.version_key(version) and visible_cdn.available() and API_SECRET:
            try:
                previous_version = _versions.get(key)
                count_changed = bool(previous_version and version
                                     and version.get("count") != previous_version.get("count"))
                if count_changed:
                    # A hard deletion has no row in list_changed_rows to act as a tombstone. Use a new
                    # version-keyed CDN namespace so a prior day's cached page cannot resurrect the deleted row.
                    rows = _load_rpc_pages(kind, HISTORY_START.isoformat(), visible=True,
                                           version=visible_cdn.version_key(version))
                else:
                    # Today's pages from the CDN, patched with the rows changed since midnight: the database is read
                    # in full about once a day, not after every write.
                    now = time.time()                       # one instant for the key and the watermark
                    rows = _patch_day_pages(kind, _load_rpc_pages(kind, HISTORY_START.isoformat(), visible=True,
                                                                  version=visible_cdn.day_key(now)),
                                            visible_cdn.day_start_iso(now))
                    if rows is None:                        # too many changes today to patch: this version's pages
                        rows = _load_rpc_pages(kind, HISTORY_START.isoformat(), visible=True,
                                               version=visible_cdn.version_key(version))
            except (httpx.HTTPError, ValueError, RuntimeError) as e:
                visible_cdn.failed()
                rows = None
                log.warning("visible %s through the CDN failed, reading the database for an hour: %s", kind, e)
        if rows is None:
            rows = _load_rpc_pages(kind, HISTORY_START.isoformat(), visible=True)
        if version:
            _versions[key] = version
            _full_loaded_at[key] = time.monotonic()
            _full_loaded_wall[key] = time.time()
    except (httpx.HTTPError, ValueError, RuntimeError) as e:
        log.error("loading visible %s failed: %s", kind, e)
        if hit:
            return hit[1]
        raise HTTPException(503, f"Market data store is unavailable for {kind}.")
    _cache[key] = (time.monotonic(), rows)
    _save_disk(key)
    return rows


def deals() -> list[dict]:
    """Transaction records only; proposed investment solicitations are excluded from all deal-flow metrics."""
    visible = [d for d in _load_visible("deals")
               if deals_mod.is_visible(d) and not deals_mod.is_investment_opportunity(d)]
    investors.learn_variants(visible)
    return deals_mod.inherit_sectors(visible)


def opportunities() -> list[dict]:
    """Proposed investment opportunities, separate from transaction and capital-flow calculations."""
    return [{**d, "record_type": "investment_opportunity"}
            for d in _load_visible("deals")
            if deals_mod.is_visible(d) and deals_mod.is_investment_opportunity(d)]


def _visible_events(rows: list[dict]) -> list[dict]:
    """Events the product shows: placed in an African market, not reviewed out of scope, and about a company
    (event_filters). Events with no country are mostly foreign stories the news search returned, and political
    or personal stories matched by a signal rule; both stay stored for audit."""
    from src.engines import headline_translate
    from src.engines.event_filters import is_corporate_event
    return [e for e in rows if not e.get("excluded") and not e.get("merged_into")
            and (e.get("country") or e.get("countries"))
            # An Arabic headline is judged by its English rendering; untranslated, only by a transaction rule.
            and is_corporate_event(e.get("headline_en") or e.get("headline") or "", e.get("signal_type"))
            and (e.get("headline_en") or not headline_translate.is_arabic(e.get("headline"))
                 or e.get("signal_type") in {"m_and_a_activity", "insider_activity"})]


def events() -> list[dict]:
    return _visible_events(_load_visible("events"))


def _country_or_404(code: str) -> ac.Country:
    """A country from its ISO code ("NG", "ng", "NGA") or its name ("Nigeria", "Ivory Coast")."""
    value = (code or "").strip()
    c = ac.get(value) or (next(iter(ac.countries_in_text(value)), None) if len(value) > 3 else None)
    if c is None:
        raise HTTPException(404, "Deal Intelligence covers the 54 African countries. Use one of them, by name (Nigeria) or code (NG).")
    return c


# ── Countries, currencies, coverage ───────────────────────────────────────────

_countries_cache: dict = {"key": None, "value": None}


@router.get("/api/countries")
async def countries() -> dict:
    ds, es = deals(), events()
    today = datetime.now(timezone.utc).date()
    # The table is a pass over every record for 54 countries; it is recomputed when the data or the day changes.
    key = (id(ds), len(ds), id(es), len(es), today)
    if _countries_cache["key"] == key:
        return _countries_cache["value"]
    first_year: dict[str, int] = {}
    recent: dict[str, int] = {}
    amounts: dict[str, list[float]] = {}
    unassigned = 0
    for d in ds:
        year = (d.get("announced") or "")[:4]
        isos = [i for i in (d.get("countries") or [d.get("country")]) if i]
        unassigned += not isos
        for iso in isos:
            if year.isdigit():
                first_year[iso] = min(first_year.get(iso, 9999), int(year))
            if country_profile.in_last_12_months(d.get("announced"), today):
                recent[iso] = recent.get(iso, 0) + 1
            if (d.get("amount_usd") or 0) > 0:
                amounts.setdefault(iso, []).append(float(d["amount_usd"]))
    rows = []
    for c in ac.COUNTRIES:
        risk = country_risk.assess(c, fx=lambda _: None)
        cov = coverage.country_row(c, ds, es)
        source_quality = official_sources.audit_country(c.iso2, ds, es)
        rows.append({"iso2": c.iso2, "name": c.name, "region": c.region, "currency": c.currency,
                     "exchange": c.exchange, "risk_score": risk["score"], "risk_tier": risk["tier"],
                     "risk_coverage": risk["coverage"], "coverage_tier": cov["tier"], "deals": cov["deals"],
                     "events": cov["events"], "deal_value_usd": cov["deal_value_usd"],
                     "first_year": first_year.get(c.iso2), "deals_last_12m": recent.get(c.iso2, 0),
                     "deals_with_amount": len(amounts.get(c.iso2, [])),
                     "median_disclosed_usd": round(statistics.median(amounts[c.iso2])) if amounts.get(c.iso2) else None,
                     "largest_disclosed_usd": round(max(amounts[c.iso2])) if amounts.get(c.iso2) else None,
                     "risk_partial": risk["partial"],
                     "source_quality": source_quality})
    value = {"countries": rows, "data_as_of": country_risk.load_snapshot().get("retrieved"),
             "history_start": f"{country_profile.HISTORY_START_YEAR}-01-01", "unassigned_deals": unassigned,
             "total_deals": len(ds),
             "notes": ["Deal value is the sum of disclosed amounts; a deal naming several countries counts in full "
                       "for each.", "Last 12 months is the current calendar month and the 11 before it."]}
    _countries_cache.update(key=key, value=value)
    return value


@router.get("/api/countries/{code}/history")
async def country_history(code: str, since: int = Query(1960, ge=1960, le=2100),
                          until: Optional[int] = Query(None, ge=1960, le=2100),
                          snapshots: int = Query(30, ge=1, le=365)) -> dict:
    """Annual reconstructed history plus archived daily snapshots where configured."""
    c = _country_or_404(code)
    history = country_risk.historical_scores(c, since=since, until=until)
    # Deal/event history begins with the earliest dated record currently held in the dataset,
    # not a claim that this is the earliest transaction that occurred in the country.
    all_deals, all_events = deals(), events()
    def belongs_to_country(record: dict) -> bool:
        raw = ([record.get("country")] if record.get("country") else []) + (record.get("countries") or [])
        for value in raw:
            resolved = ac.resolve(country=value)
            if resolved and resolved.iso2 == c.iso2:
                return True
        return False
    country_deals = [d for d in all_deals if belongs_to_country(d)]
    country_events = [e for e in all_events if belongs_to_country(e)]
    def _record_year(record: dict, keys: tuple[str, ...]) -> Optional[int]:
        for key in keys:
            value = record.get(key)
            if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
                year = int(value[:4])
                if 1900 <= year <= 2100:
                    return year
        return None
    deal_years = {id(d): _record_year(d, ("announced", "date", "published")) for d in country_deals}
    event_years = {id(e): _record_year(e, ("day", "date", "announced", "published", "timestamp")) for e in country_events}
    first_years = [y for y in [*deal_years.values(), *event_years.values()] if y is not None]
    activity_start = min(first_years) if first_years else None
    activity_end = max(first_years) if first_years else None
    activity = []
    # Return only years with dated records. An absent year is unknown coverage, not zero activity.
    activity_years = sorted({y for y in [*deal_years.values(), *event_years.values()] if y is not None})
    if activity_years:
        for year in activity_years:
            yd = [d for d in country_deals if deal_years[id(d)] == year]
            ye = [e for e in country_events if event_years[id(e)] == year]
            audit = official_sources.audit_country(c.iso2, yd, ye)
            activity.append({
                "year": year,
                "deal_records": len(yd),
                "event_records": len(ye),
                "disclosed_deal_value_usd": round(sum(float(d.get("amount_usd") or 0) for d in yd)),
                "deals_with_official_host": audit["deal_records_with_official_host"],
                "events_with_official_host": audit["event_records_with_official_host"],
                "source_links_checked": audit["source_links_checked"],
                "official_host_matched_links": audit["official_host_matched_links"],
                "dated_records": len(yd) + len(ye),
            })
    archived = []
    if _configured():
        try:
            r = _rpc_sync("list_country_risk_snapshots", {"p_iso2": c.iso2, "p_limit": 1})
            if r.status_code == 200:
                archived = r.json() or []
            else:
                log.warning("country snapshot history unavailable: %s %s", r.status_code, r.text[:200])
        except (httpx.HTTPError, ValueError) as exc:
            log.warning("country snapshot history unavailable: %s", type(exc).__name__)
    return {**history, "archived_snapshots": archived,
            "market_activity": activity,
            "market_activity_start_year": activity_start,
            "market_activity_end_year": activity_end,
            "market_activity_note": "Counts reflect dated records currently present in the product database, not a complete census of transactions. Earlier years with no row may reflect missing historical coverage rather than zero activity. Amounts include disclosed/normalized values only and do not estimate undisclosed deals.",
            "snapshot_note": "No archived snapshots have been captured yet. The annual series is a reconstruction from currently available historical source observations, not a stored history of what the product knew at each past date."}


@router.get("/api/countries/compare")
async def countries_compare(codes: str = Query(..., max_length=40)) -> dict:
    """Two to four countries side by side: risk, deal flow, investor origin, market, rates, currency and outlook."""
    from src.engines import country_dashboard as cd
    from src.engines import country_intelligence as ci
    wanted = [x for x in re.split(r"[,\s]+", codes) if x][:4]
    countries = []
    for code in wanted:
        c = _country_or_404(code)
        if c.iso2 not in [x.iso2 for x in countries]:
            countries.append(c)
    if len(countries) < 2:
        raise HTTPException(400, "Compare at least two countries, for example codes=NG,KE.")
    ds = deals()
    parts = await _country_parts([c.iso2 for c in countries])
    rows = []
    for c in countries:
        dash = await _country_dashboard(c, ds, parts)
        risk = await run_in_threadpool(country_risk.assess, c)
        currency = await run_in_threadpool(market_risk.currency_risk, c.currency)
        current_signals = await run_in_threadpool(country_risk.current_macro_signals, c)
        intelligence = await run_in_threadpool(ci.build, c.iso2, c.iso3, ds, events(), risk, current_signals, dash)
        row = cd.compare_row(c, risk, dash["benchmarks"], dash["investor_origin"], dash["market"], dash["rates"],
                             dash["outlook"], currency)
        macro_rows = {item["indicator"]: item for item in intelligence["macro"]["rows"]}
        gdp = macro_rows.get("NY.GDP.MKTP.KD.ZG") or {}
        inflation = macro_rows.get("FP.CPI.TOTL.ZG") or {}
        recent_inflation = inflation.get("more_recent") or {}
        fx = macro_rows.get("PA.NUS.FCRF") or {}
        leading_sector = ci.most_specialised_sector(intelligence["opportunities"]["sectors"])
        row.update({
            "macro_coverage": intelligence["coverage"]["macro_coverage"],
            "wdi_gdp_growth": (gdp.get("latest") or {}).get("value"),
            "wdi_gdp_growth_year": gdp.get("observation_year"),
            "wdi_inflation": recent_inflation.get("value") if recent_inflation else (inflation.get("latest") or {}).get("value"),
            "wdi_inflation_year": None if recent_inflation else inflation.get("observation_year"),
            "wdi_inflation_period": recent_inflation.get("period"),
            "wdi_fx_trend": fx.get("trend"),
            "deal_count_change_pct": intelligence["capital_flows"]["deal_count_change_pct"],
            "top_specialised_sector": leading_sector.get("sector") if leading_sector else None,
            "top_sector_specialisation": leading_sector.get("relative_specialisation") if leading_sector else None,
        })
        rows.append(row)
    return {"countries": rows, "as_of": datetime.now(timezone.utc).date().isoformat()}


@router.get("/api/countries/{code}")
async def country(code: str) -> dict:
    c = _country_or_404(code)
    ds, es = deals(), events()
    return {
        "country": {k: getattr(c, k) for k in ("iso2", "iso3", "name", "region", "languages", "currency", "exchange",
                                               "yahoo_suffix", "central_bank", "securities_regulator")},
        "risk": await run_in_threadpool(country_risk.assess, c),
        "current_signals": await run_in_threadpool(country_risk.current_macro_signals, c),
        "currency": await run_in_threadpool(market_risk.currency_risk, c.currency),
        "coverage": coverage.country_row(c, ds, es),
        "source_quality": official_sources.audit_country(c.iso2, ds, es),
        "deals": deals_mod.search(ds, country=c.iso2, limit=25),
        "deals_total": len(deals_mod.search(ds, country=c.iso2, limit=max(len(ds), 1))),
        "events": sorted([e for e in es if c.iso2 in (e.get("countries") or [e.get("country")])],
                         key=lambda e: e.get("day") or "", reverse=True)[:25],
        "events_total": sum(1 for e in es if c.iso2 in (e.get("countries") or [e.get("country")])),
        "investors": investors.leaderboard(deals_mod.search(ds, country=c.iso2, limit=5000), limit=10),
        "profile": country_profile.build(c.iso2, ds, es, today=datetime.now(timezone.utc).date()),
        "history_start": HISTORY_START.isoformat(),
    }


async def _country_signals(codes: list[str]) -> dict[str, dict]:
    """For country alerts: each followed country's risk tier and the one before it, its latest policy-rate decision
    (recent if within a fortnight), its currency's move against the dollar over the last week, and its elections.
    A part that cannot be read is left out, never guessed."""
    from src.engines import country_dashboard as cd
    from src.engines import country_risk as cr
    from src.engines import instruments
    today = datetime.now(timezone.utc).date()
    out: dict[str, dict] = {}
    try:
        blocks = await run_in_threadpool(_instruments)
    except Exception:                            # noqa: BLE001
        blocks = {}
    policy = {r["country"]: r for r in instruments.policy_rates(cr.load_current_signals_snapshot(), blocks.get("policy_rates"))}
    fx_now, fx_then, rates_then = {}, {}, {}
    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # The policy rates stored a week ago: a decision is a change of rate, whatever date a bank's page shows.
            r = await _rpc(client, "list_market_snapshots", {"p_kind": "instruments",
                                                            "p_on_or_before": (today - timedelta(days=7)).isoformat()})
            for row in (r.json() if r.status_code == 200 else []) or []:
                if isinstance(row, dict) and row.get("scope") == "policy_rates":
                    rates_then = {x.get("country"): x.get("rate") for x in (row.get("payload") or {}).get("rows") or []
                                  if isinstance(x, dict)}
            for when, target in ((today, fx_now), (today - timedelta(days=7), fx_then)):
                r = await _rpc(client, "list_market_snapshots", {"p_kind": "fx", "p_on_or_before": when.isoformat()})
                rows = r.json() if r.status_code == 200 else []
                row = rows[0] if isinstance(rows, list) and rows else (rows if isinstance(rows, dict) else {})
                target.update(((row.get("payload") or {}).get("rates") or {}), _date=row.get("snapshot_date"))
    except (httpx.HTTPError, ValueError):
        pass
    for code in codes:
        c = ac.get(code)
        if not c:
            continue
        sig: dict = {"name": c.name, "elections": cd.elections(code, today)}
        sig["elections"] = [{"label": d["label"] if len(e["dates"]) > 1 else e["label"], "date": d["date"],
                             "page": e.get("page")} for e in sig["elections"] for d in e["dates"] if not d["past"]]
        p = policy.get(code)
        if p and p.get("rate") is not None and p.get("date_kind") != "observation":
            # Only a dated decision counts as recent: "published" and "confirmed" dates are when the bank's page
            # was dated or read, not when it decided.
            recent = False
            if p.get("date_kind") == "decision" and p.get("date"):
                try:
                    recent = (today - date.fromisoformat(str(p["date"])[:10])).days <= 14
                except ValueError:
                    recent = False
            previous = rates_then.get(code)
            sig["policy"] = {"rate": p.get("rate"), "date": str(p.get("date") or "")[:10] or None,
                             "source": p.get("source"), "source_url": p.get("source_url"), "recent": recent,
                             "previous": previous if isinstance(previous, (int, float)) else None,
                             "month": today.isoformat()[:7], "today": today.isoformat()}
        now_rate, then_rate = fx_now.get(c.currency), fx_then.get(c.currency)
        if isinstance(now_rate, (int, float)) and isinstance(then_rate, (int, float)) and then_rate > 0 \
                and fx_now.get("_date") != fx_then.get("_date"):
            sig["fx"] = {"currency": c.currency, "change": round(now_rate / then_rate - 1, 4), "per_usd": now_rate,
                         "date": fx_now.get("_date")}
        try:
            r = await run_in_threadpool(_rpc_sync, "list_country_risk_snapshots", {"p_iso2": code, "p_limit": 2})
            snaps = r.json() if r.status_code == 200 else []
            if isinstance(snaps, list) and len(snaps) == 2:
                sig["risk"] = {"tier": snaps[0].get("tier"), "previous_tier": snaps[1].get("tier"),
                               "date": snaps[0].get("snapshot_date")}
        except (httpx.HTTPError, ValueError):
            pass
        out[code] = sig
    return out


async def _country_parts(codes: list[str]) -> tuple[dict, list[dict], list[dict], list[dict], list[dict]]:
    """Shared inputs for country dashboards: the markets overview, policy rates, Treasury bill blocks and stablecoin
    rates. Each part falls back to empty, so one missing source never blanks a page."""
    from src.engines import country_risk, instruments, markets
    try:
        snap = await run_in_threadpool(_market_snapshot)
    except HTTPException:
        snap = {}
    overview = markets.overview(snap) if snap else {}
    try:
        blocks = await run_in_threadpool(_instruments)
    except Exception:                            # noqa: BLE001
        blocks = {}
    policy = instruments.policy_rates(country_risk.load_current_signals_snapshot(), blocks.get("policy_rates"))
    tbills = [b for k, b in blocks.items() if k.startswith("tbill_") and b.get("rows")]
    try:
        coins = (await markets_stablecoins()).get("rates") or []
    except Exception:                            # noqa: BLE001
        coins = []
    return snap, [overview], policy, tbills, coins


async def _country_dashboard(c: ac.Country, ds: list[dict], parts: tuple) -> dict:
    from src.engines import country_dashboard as cd
    from src.engines import investor_origin, markets
    snap, (overview,), policy, tbills, coins = parts
    today = datetime.now(timezone.utc).date()
    investor_origin.use_homes(await investor_homes())
    exchange = next((t["exchange"] for t in overview.get("exchanges") or [] if t.get("country") == c.iso2), None)
    largest = (markets.screener(snap, exchange=exchange, sort="mcap", limit=10).get("rows") or []) if exchange and snap else []
    outlook = await run_in_threadpool(cd.imf_outlook, c.iso3, today)
    return {
        "market": cd.market_block(c.iso2, overview, largest),
        "rates": cd.rates_block(c.iso2, policy, tbills, coins),
        "investor_origin": cd.investor_origin(c.iso2, ds, today),
        "benchmarks": cd.benchmarks(c.iso2, ds, today),
        "elections": cd.elections(c.iso2, today),
        "outlook": outlook,
        "regional_outlook": cd.regional_outlook(c.iso3),
    }


@router.get("/api/countries/{code}/dashboard")
async def country_dashboard_view(code: str) -> dict:
    """The country page's live dashboard and expanded source-aware intelligence in one response."""
    from src.engines import country_intelligence as ci

    c = _country_or_404(code)
    ds, es = deals(), events()
    dashboard = await _country_dashboard(c, ds, await _country_parts([c.iso2]))
    risk = await run_in_threadpool(country_risk.assess, c)
    current_signals = await run_in_threadpool(country_risk.current_macro_signals, c)
    dashboard["intelligence"] = await run_in_threadpool(
        ci.build, c.iso2, c.iso3, ds, es, risk, current_signals, dashboard
    )
    return dashboard


@router.get("/api/countries/{code}/intelligence")
async def country_intelligence_view(code: str) -> dict:
    """Source-aware intelligence block; reuses the dashboard aggregation and its data contract."""
    dashboard = await country_dashboard_view(code)
    return dashboard["intelligence"]


@router.get("/api/currencies")
async def currencies() -> dict:
    return {"currencies": market_risk.all_currencies()}


@router.get("/api/coverage")
async def coverage_matrix(year: Optional[int] = Query(None, ge=1990, le=2100)) -> dict:
    return {**coverage.matrix(deals(), events(), year), "history_start": HISTORY_START.isoformat()}


# ── Deals, comparables, investors, funds, events ──────────────────────────────

@router.get("/api/deals")
async def deal_search(q: str = "", country: Optional[str] = None, type: Optional[str] = None,
                      sector: Optional[str] = None, investor: Optional[str] = None, since: Optional[str] = None,
                      until: Optional[str] = None, min_usd: Optional[float] = Query(None, ge=0),
                      max_usd: Optional[float] = Query(None, ge=0), stage: Optional[str] = Query(None, pattern="^(rumoured|announced|completed)$"),
                      sort_by: str = Query("relevance", pattern="^(relevance|newest|largest|recently_completed)$"),
                      limit: int = Query(50, ge=1, le=100),
                      offset: int = Query(0, ge=0, le=100000),
                      chronological: bool = False) -> dict:
    if min_usd is not None and max_usd is not None and min_usd > max_usd:
        raise HTTPException(status_code=422, detail="Minimum amount cannot exceed maximum amount.")
    country = _country_or_404(country).iso2 if country else None
    ds = deals()
    # The store is already cached in memory. Filter before slicing so pagination
    # covers the complete matching result set rather than only the first page.
    matching = deals_mod.search(ds, q=q, country=country, deal_type=type, sector=sector, since=since, until=until,
                                investor=investor, min_usd=min_usd, max_usd=max_usd, stage=stage,
                                limit=max(len(ds), 1))
    # Explicit sort choices are deterministic and must not be changed by behavioural reranking.
    if sort_by == "largest":
        matching.sort(key=lambda deal: (deal.get("amount_usd") is not None, deal.get("amount_usd") or 0,
                                        deal.get("announced") or ""), reverse=True)
    elif sort_by == "recently_completed":
        matching = [deal for deal in matching if deal.get("stage") == "completed"]
        matching.sort(key=lambda deal: deal.get("announced") or "", reverse=True)
    elif sort_by == "newest" or chronological:
        matching.sort(key=lambda deal: deal.get("announced") or "", reverse=True)
    else:
        interest = await run_in_threadpool(_behavioral_interest_scores)
        matching = _rerank_with_behavioral_interest(matching, interest)
    total_matching = len(matching)
    rows = matching[offset:offset + limit]
    from src.engines import deal_sanity, provenance
    out = []
    for d in rows:
        n = len(provenance.stories(d.get("sources") or []))
        row = {**d, "independent_stories": n, "verification": "corroborated" if n >= 2 else "single source"}
        if since:
            # A dated window (the daily roundup, the week in review): the checks the morning email applies, so a
            # shared card never shows a figure the email held back. Posts read this field to hold deals back.
            row["review_flags"] = deal_sanity.flags(d, matching)
        # Research-facing signals for every search, in their own field so they never change which deals a post shows.
        row["quality_signals"] = deal_sanity.display_flags(row, matching)
        row["data_gaps"] = deal_sanity.data_gaps(row)
        out.append(row)
    return {"total_in_database": len(ds), "total_matching": total_matching, "offset": offset,
            "limit": limit, "count": len(out), "deals": out}


@router.get("/api/opportunities")
async def opportunity_search(q: str = "", country: Optional[str] = None, sector: Optional[str] = None,
                            since: Optional[str] = None, until: Optional[str] = None,
                            limit: int = Query(50, ge=1, le=100),
                            offset: int = Query(0, ge=0, le=100000)) -> dict:
    """Search proposed investments separately; these records never enter deal-flow metrics."""
    c = _country_or_404(country).iso2 if country else None
    rows = opportunities()
    needle = q.strip().casefold()
    matching = []
    for d in rows:
        searchable = " ".join(str(d.get(k) or "") for k in
                              ("headline", "target", "buyer", "soliciting_party", "opportunity_title"))
        searchable += " " + " ".join(str(x) for x in (d.get("investors") or []))
        if (needle and needle not in searchable.casefold()) or (c and c not in (d.get("countries") or [d.get("country")])):
            continue
        if sector and sector != d.get("sector"):
            continue
        if since and (d.get("announced") or "") < since:
            continue
        if until and (d.get("announced") or "") > until:
            continue
        matching.append(d)
    matching.sort(key=lambda d: d.get("announced") or "", reverse=True)
    page = matching[offset:offset + limit]
    from src.engines import provenance
    out = []
    for d in page:
        n = len(provenance.stories(d.get("sources") or []))
        out.append({**d, "independent_stories": n,
                    "verification": "corroborated" if n >= 2 else "single source"})
    return {"total_in_database": len(rows), "total_matching": len(matching),
            "offset": offset, "limit": limit, "count": len(out), "opportunities": out}


_DEAL_EVAL = Path(__file__).resolve().parents[1] / "evaluation" / "deals" / "results.json"


def _field_accuracy() -> Optional[dict]:
    """Measured accuracy of each extracted field on the held-out evaluation set, shown next to the record."""
    try:
        r = json.loads(_DEAL_EVAL.read_text()).get("heldout_extraction") or {}
    except (OSError, ValueError):
        return None
    f = (r.get("fields") or {}).get("all") or {}
    return {"set": "held-out evaluation set", "fields": f, "fully_correct_record": (r.get("fields") or {}).get("fully_correct_record"),
            "detection": (r.get("detection") or {}).get("all")}


def _one_deal(deal_id: str) -> Optional[dict]:
    """One stored deal, following merge links, read on its own: a few KB of database egress where a cold instance
    would otherwise download every deal and event. None when the store cannot answer."""
    seen: set[str] = set()
    current = deal_id
    for _ in range(5):
        if current in seen:
            return None
        seen.add(current)
        r = _rpc_sync("get_deal_row", {"p_id": current}, 10)
        if r.status_code != 200:
            return None
        row = r.json()
        if not isinstance(row, dict):
            return {}
        if not row.get("merged_into"):
            return row
        current = row["merged_into"]
    return None


def _party_payload(d: dict) -> list[dict]:
    """Parties of a deal, each with the sentence and article it was read from when the record keeps that evidence."""
    found: dict = {}
    for e in d.get("investor_evidence") or []:
        if isinstance(e, dict) and isinstance(e.get("name"), str) and isinstance(e.get("sentence"), str):
            found.setdefault(investors.canonical(e["name"]).lower(), e)
    out = []
    for n, r in investors.parties(d):
        row = {"name": n, "role": r}
        e = found.get(n.lower())
        if e and e["sentence"].strip():
            url = e.get("url") if isinstance(e.get("url"), str) and e["url"].startswith(("https://", "http://")) else None
            row["evidence"] = {"sentence": e["sentence"].strip()[:400], "url": url}
        out.append(row)
    return out


@router.get("/api/deals/{deal_id}")
async def deal(deal_id: str, comparables: bool = True) -> dict:
    from src.engines import provenance
    if not comparables and "deals" not in _cache and _configured():
        # A public deal page or its preview card (crawlers open these by the thousand): read this one deal rather
        # than load the whole store into a fresh instance.
        d = await run_in_threadpool(_one_deal, deal_id)
        if d is not None:
            if not d or not deals_mod.is_visible(d) or deals_mod.is_investment_opportunity(d):
                raise HTTPException(404, "Deal not found.")
            return {"deal": d, "verification": provenance.verify(d), "field_accuracy": _field_accuracy(),
                    "parties": _party_payload(d), "comparables": []}
    stored = {d.get("id"): d for d in deals()}
    d = stored.get(deal_id)
    if d is None and _configured():
        # Not visible under this id: an older link to a report merged into another record. Follow it with one-row
        # reads instead of loading every hidden record.
        found = await run_in_threadpool(_one_deal, deal_id)
        d = stored.get(found["id"]) if found and found.get("id") in stored else (found or None)
    elif d is None:
        full = {x.get("id"): x for x in _load("deals")}
        d = full.get(deals_mod.canonical_id(deal_id, full))
    if d is None or not deals_mod.is_visible(d) or deals_mod.is_investment_opportunity(d):
        raise HTTPException(404, "Deal not found.")
    from src.engines import deal_sanity
    return {"deal": {**d, "quality_signals": deal_sanity.display_flags(d, deals()),
                     "data_gaps": deal_sanity.data_gaps(d)}, "verification": provenance.verify(d),
            "field_accuracy": _field_accuracy(),
            "parties": _party_payload(d),
            "comparables": deals_mod.comparables(deals(), sector=d.get("sector"), country=d.get("country"),
                                                 deal_type=d.get("deal_type"), amount_usd=d.get("amount_usd"),
                                                 exclude_id=d["id"], limit=10) if comparables else []}


@router.get("/api/comparables")
async def comparables(deal_id: Optional[str] = None, sector: Optional[str] = None, country: Optional[str] = None,
                      type: Optional[str] = None, amount_usd: Optional[float] = None,
                      limit: int = Query(15, ge=1, le=50)) -> dict:
    country = _country_or_404(country).iso2 if country else None
    ds = deals()
    if deal_id:
        d = next((d for d in ds if d.get("id") == deal_id), None)
        if d is None:
            raise HTTPException(404, "Deal not found.")
        sector, country, type, amount_usd = d.get("sector"), d.get("country"), d.get("deal_type"), d.get("amount_usd")
    return deals_mod.comparables(ds, sector=sector, country=country, deal_type=type, amount_usd=amount_usd,
                                 exclude_id=deal_id, limit=limit)


@router.get("/api/investors")
async def investor_board(role: Optional[str] = None, kind: Optional[str] = None,
                         sector: Optional[str] = None, country: Optional[str] = None, stage: Optional[str] = None,
                         type: Optional[str] = None, q: str = "", since: Optional[str] = None, until: Optional[str] = None,
                         min_usd: Optional[float] = Query(None, ge=0), max_usd: Optional[float] = Query(None, ge=0),
                         lead_only: bool = False,
                         limit: int = Query(50, ge=1, le=100),
                         offset: int = Query(0, ge=0, le=100000)) -> dict:
    """Investor screener: parties ranked on the deals that match the filters (sector, country, round stage,
    deal type, dates, round size), optionally only those that led a round."""
    if country:
        # The screener accepts a name ("Kenya", "Ivory Coast") as well as an ISO code.
        named = ac.get(country) or next(iter(ac.countries_in_text(country)), None)
        country = (named or _country_or_404(country)).iso2
    scope = investors.filter_deals(deals(), sector=sector, country=country, stage=stage, deal_type=type,
                                   since=since, until=until, min_usd=min_usd, max_usd=max_usd)
    matching = investors.leaderboard(scope, role=role, kind=kind, lead_only=lead_only,
                                     limit=max(len(scope) * 2, 1000), query=q[:100])
    total_matching = len(matching)
    deals_with_sources = sum(1 for d in scope
                             if any(isinstance(s, dict) and (s.get("url") or "").startswith(("http://", "https://"))
                                    for s in d.get("sources") or []))
    return {"investors": matching[offset:offset + limit], "total_matching": total_matching,
            "offset": offset, "limit": limit, "deals_in_scope": len(scope),
            "deals_with_sources": deals_with_sources,
            "registry": [{"name": i.name, "type": i.kind, "hq": i.hq, "aliases": list(i.aliases)}
                         for i in investors.REGISTRY]}


@router.get("/api/investors/fit")
async def investor_fit(sector: Optional[str] = None, country: Optional[str] = None, stage: Optional[str] = None,
                       target_round_usd: Optional[float] = Query(None, gt=0, le=20_000_000_000),
                       limit: int = Query(25, ge=1, le=100)) -> dict:
    """Rank investors by evidence from reported equity rounds matching an opportunity."""
    if not any((sector, country, stage, target_round_usd is not None)):
        raise HTTPException(422, "Give at least one of sector, country, stage, or target round size.")
    if country:
        named = ac.get(country) or next(iter(ac.countries_in_text(country)), None)
        country = (named or _country_or_404(country)).iso2
    rows = investors.fit(deals(), sector=sector, country=country, stage=stage,
                         target_round_usd=target_round_usd, limit=limit)
    from src.engines import investor_mandates
    rows = [{**row, "mandate": investor_mandates.get(row["name"])} for row in rows]
    return {"results": rows, "criteria": {"sector": sector, "country": country, "stage": stage,
                                          "target_round_usd": target_round_usd},
            "score_note": "Evidence-fit score from reported equity rounds, not a probability of investing. "
                          "Reported round sizes are not investor cheque sizes."}


@router.get("/api/founder-programmes")
async def founder_programmes() -> dict:
    """Grants, accelerators and prizes open to African founders, from each programme's own pages."""
    from src.engines import founder_programmes as fp
    return {"programmes": fp.all_with_review(),
            "note": "Described from each programme's own pages on the date shown. Deadlines and whether a call is "
                    "open are not recorded because they change: check the programme's page before you apply. Each page is read "
                    "weekly. A programme found or re-read automatically is labelled as such: its wording is copied from the "
                    "official page and was not reviewed by a person. An entry whose page changed, or that was last "
                    "reviewed over 60 days ago, is marked as being re-verified until it is re-read."}


@router.get("/api/investors/{name}")
async def investor(name: str) -> dict:
    ds = deals()
    p = investors.profile(ds, name)
    if p is not None:
        p = {**p, "portfolio": investors.portfolio(ds, p["name"])[:40],
             "fund_lifecycle": investors.fund_lifecycle(ds, p["name"]),
             "fund_activity": investors.fund_activity(ds, p["name"])}
    if p is None:
        entry = investors.registry_entry(name)
        if entry is None:
            raise HTTPException(404, "No deals found for this investor.")
        p = {"name": entry.name, "type": entry.kind, "hq": entry.hq, "in_registry": True, "deal_count": 0,
             "aliases": list(entry.aliases), "roles": {}, "recent": [],
             "source_coverage": {"deals_with_sources": 0, "deal_records": 0, "pct": 0},
             "portfolio": [], "fund_activity": []}
    from src.engines import investor_mandates
    p = {**p, "mandate": investor_mandates.get(p["name"])}
    from src.engines import investor_portfolios
    deal_portfolio = {deals_mod.normalise_name(row["company"]): row for row in p.get("portfolio", [])
                      if row.get("company")}
    published = [
        {**row, "reported_deal": deal_portfolio.get(deals_mod.normalise_name(row["company"]))}
        for row in investor_portfolios.for_investor(p["name"])
    ]
    p = {**p, "published_portfolio": published}
    return p


@router.get("/api/funds")
async def funds(limit: int = Query(50, ge=1, le=100),
                     offset: int = Query(0, ge=0, le=100000)) -> dict:
    matching = investors.funds(deals())
    return {"funds": matching[offset:offset + limit], "total_matching": len(matching),
            "offset": offset, "limit": limit}


@router.get("/api/events")
async def event_feed(country: Optional[str] = None, type: Optional[str] = None, since: Optional[str] = None,
                     q: str = "", limit: int = Query(100, ge=1, le=500),
                     offset: int = Query(0, ge=0, le=100000)) -> dict:
    rows = events()
    c = _country_or_404(country) if country else None
    out = [e for e in rows
           if (not c or c.iso2 in (e.get("countries") or [e.get("country")]))
           and (not type or e.get("signal_type") == type)
           and (not since or (e.get("day") or "") >= since)
           and (not q or q.lower() in f'{e.get("headline", "")} {e.get("headline_en") or ""}'.lower())]
    out.sort(key=lambda e: e.get("day") or "", reverse=True)
    page = [{**e, "measured": event_measures(e.get("signal_type"))} for e in out[offset:offset + limit]]
    return {"count": len(out), "offset": offset, "limit": limit, "events": page}


_measures_cache: dict[str, tuple[float, Optional[dict]]] = {}


def event_measures(signal_type: Optional[str]) -> Optional[dict]:
    """How this kind of event has played out: its graded track record in African markets (how often such a flag
    was followed by confirmation, against the base rate) and the measured market-adjusted 10-day share-price
    move after it. Graded on the type, since stored events carry no severity."""
    if not signal_type:
        return None
    hit = _measures_cache.get(signal_type)
    if hit and time.monotonic() - hit[0] < _LIVE_TTL:
        return hit[1]
    from src.engines import measured
    try:
        record = measured.track_record(signal_type, "", None, "africa")
        move = measured.expected_move(signal_type, "")
    except Exception:
        log.exception("measured lookup failed for %s", signal_type)
        return None
    out = {"grade": record.get("grade"), "label": record.get("label"), "lift": record.get("lift"),
           "n": record.get("n"), "basis": record.get("basis"), "graded_on": record.get("graded_on"),
           "move_10d": move and {k: move.get(k) for k in ("median", "p25", "p75", "n", "share_negative")}}
    _measures_cache[signal_type] = (time.monotonic(), out)
    return out


@router.get("/api/sectors/{sector}/risk")
async def sector_risk(sector: str, country: Optional[str] = None, days: int = Query(90, ge=7, le=730)) -> dict:
    if sector not in {s for s, _ in deals_mod.SECTORS}:
        raise HTTPException(404, f"Unknown sector. Choose from: {', '.join(s for s, _ in deals_mod.SECTORS)}.")
    country = _country_or_404(country).iso2 if country else None
    return market_risk.sector_risk(sector, events(), deals(), country=country, days=days)


# ── Companies and valuation ───────────────────────────────────────────────────

_profile_cache: dict[tuple, tuple[float, dict]] = {}


def _listing_for(name: str, ticker: Optional[str], country: Optional[str]) -> Optional[dict]:
    """The company's quote in the latest market snapshot: by ticker when one is given, else by name."""
    from src.engines import markets
    try:
        snap = _market_snapshot()
    except HTTPException:
        return None
    if ticker:
        exchange = company_profile.exchange_of(ticker)
        hit = markets.quote(snap, exchange, ticker) if exchange else None
        if hit or exchange:
            return hit
        # A bare symbol: the country's exchange, if the symbol is listed there.
        return next((r for r in markets.search(snap, ticker, limit=5)
                     if r["symbol"] == ticker.upper() and (not country or r["country"] == country.upper())), None)
    return markets.resolve(snap, name, country)


# Exchanges whose statements are read live from filings: their last good copy is kept for when the exchange is down.
_STORED_STATEMENT_EXCHANGES = {"ngx", "nse"}


async def _statements_fallback(profile: dict, listing: Optional[dict]) -> None:
    """Keep the last good statements of a filing-based listing, and serve that copy, dated, when the exchange returns
    none (NGX's data API stopped answering on 1 December 2026 and every Lagos profile lost its statements)."""
    ref = profile.get("listing") or listing or {}
    exchange, symbol = str(ref.get("exchange") or "").lower(), str(ref.get("symbol") or "").upper()
    if exchange not in _STORED_STATEMENT_EXCHANGES or not symbol or not _configured():
        return
    key = f"{exchange}:{symbol}"
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            if profile.get("financials"):
                await _rpc(client, "save_listing_statements", {"p_listing": key, "p_data": {
                    "financials": profile["financials"], "filings": profile.get("filings") or []}})
                return
            r = await _rpc(client, "get_listing_statements", {"p_listing": key})
    except Exception as e:                            # the live profile stands; the copy is a bonus
        log.warning("stored statements unavailable for %s: %s", key, e)
        return
    saved = r.json() if r.status_code == 200 else None
    if not isinstance(saved, dict) or not saved.get("financials"):
        return
    day = str(saved.get("saved_at") or "")[:10]
    fin = dict(saved["financials"])
    fin["source"] = f"{fin.get('source') or 'Exchange statements'} (stored copy, last read {day})"
    fin["stored_copy"] = {"saved_at": saved.get("saved_at"),
                          "note": f"The exchange did not answer; these are the statements as last read on {day}."}
    profile["financials"] = fin
    if not profile.get("filings"):
        profile["filings"] = saved.get("filings") or []
    profile.pop("financials_note", None)
    profile.setdefault("sources", []).append(fin["source"])


@router.get("/api/companies/profile")
async def company(name: str = Query(..., min_length=1, max_length=120), ticker: Optional[str] = None,
                  country: Optional[str] = None, cik: Optional[int] = None,
                  exchange: Optional[str] = Query(None, max_length=8), symbol: Optional[str] = Query(None, max_length=20)) -> dict:
    """A company's profile. `exchange` and `symbol` name a listing in the market snapshot exactly (the markets
    pages link this way); otherwise a ticker or the name is resolved against it."""
    if country:                                      # an ISO code or a country name ("Kenya")
        found = ac.get(country) or next(iter(ac.countries_in_text(country)), None)
        # A market outside Africa (e.g. "United States") is not an error: the listing is found from the ticker.
        country = found.iso2 if found else None
    key = (name.lower(), (ticker or "").upper(), (country or "").upper(), cik, (exchange or "").lower(),
           (symbol or "").upper())
    hit = _profile_cache.get(key)
    if hit and time.monotonic() - hit[0] < 6 * 3600:
        return hit[1]
    if exchange and symbol:
        from src.engines import markets
        snap = await run_in_threadpool(_market_snapshot)
        listing = markets.quote(snap, exchange.lower(), symbol)
    else:
        listing = await run_in_threadpool(_listing_for, name, ticker, country)
    profile = await run_in_threadpool(company_profile.build, name, ticker.upper() if ticker else None, country,
                                      deals(), cik, None, listing, None, False)
    await _statements_fallback(profile, listing)
    profile["valuation"] = market_risk.valuation_view(profile.get("name") or name, deals(), profile)
    from src.engines import company_directory
    try:
        profile["peers"] = company_directory.peers(await run_in_threadpool(_directory), profile.get("name") or name)
    except Exception as e:                      # peers are an extra: the profile never fails because of them
        log.info("company peers unavailable: %s", e)
        profile["peers"] = []
    # Official records naming the company: competition-authority merger decisions and development-finance
    # investment disclosures (dated, linked to the publisher's own document).
    from src.engines import official_records
    profile["official_records"] = await run_in_threadpool(official_records.records_for, profile.get("name") or name,
                                                          ticker.upper() if ticker else None)
    # The company's own website, read by the independent five-minute enrichment worker: queued here when known.
    from src import company_web
    site = (profile.get("identity") or {}).get("website")
    if not site:
        # A licensed institution's register entry often gives its website, from which its annual report is read.
        from src.engines import licensed_institutions
        hit = licensed_institutions.lookup(profile.get("name") or name, profile.get("country"))
        if hit and hit.get("website"):
            site = hit["website"]
            profile["identity"] = {**(profile.get("identity") or {}), "website": site}
    stored = await run_in_threadpool(company_web.request, profile.get("name") or name, site, profile.get("country"),
                                     profile.pop("filing_pending_ocr", None))
    filing_src = profile.get("governance_source")       # the exchange filing to read the board from, if any
    if stored:
        profile["web"] = {"website": stored.get("website") or (stored.get("facts") or {}).get("website"),
                          "status": stored.get("status"), "stage": stored.get("stage"),
                          "crawled_at": stored.get("crawled_at"), "facts": stored.get("facts") or None}
        facts = stored.get("facts") or {}
        if not profile.get("governance"):
            filing = facts.get("filing")
            if filing and (not filing_src or filing.get("source_url") == filing_src["url"]):
                profile["governance"] = filing          # the exchange filing, read once and stored
                profile["sources"].append("Annual statements (governance)")
            elif facts.get("report") and not filing_src:  # no exchange filing: the annual report on the company's site
                profile["governance"] = facts["report"]
                profile["sources"].append("Annual report (company website)")
        # A private company's own published statements (or its UK holding company's filed accounts), when no
        # exchange or Yahoo statements exist: shown in the same financials section, labelled with their source.
        if not profile.get("financials"):
            own = private_financials(facts)
            if own:
                profile["financials"] = own
                profile["sources"].append(own["source"])
    if filing_src and not profile.get("governance"):
        known = _governance_cache.get(filing_src["url"])
        if known:
            profile["governance"] = known
            profile["sources"].append("Annual statements (governance)")
        else:
            profile["governance_pending"] = True         # the page asks /api/companies/governance next
    elif not profile.get("governance"):
        # No exchange filing and nothing stored: the company's site and annual report are read on the spot when the
        # page asks /api/companies/governance, unless a read in the last 30 days found nothing to read.
        read_at = ((stored or {}).get("facts") or {}).get("read_at") if stored else None
        if not (read_at and _days_since(read_at) < 30):
            profile["governance_pending"] = True
    elif filing_src and profile.get("governance") and len(profile["governance"].get("board") or []) < 3:
        # A thin stored read of the filing (a weak model run): read it again so the merge can fill it in.
        profile["governance_pending"] = True
    mark = profile["valuation"].get("latest_mark")
    if mark and not profile.get("listing"):
        from src.engines import markets
        own = [d for d in deals() if deals_mod.normalise_name(d.get("target")) == deals_mod.normalise_name(profile.get("name") or name)]
        sector = next((d.get("sector") for d in sorted(own, key=lambda d: d.get("announced") or "", reverse=True)
                       if d.get("sector")), None)
        try:
            snap = await run_in_threadpool(_market_snapshot)
            profile["valuation"]["public_bridge"] = markets.valuation_bridge(
                snap, mark.get("valuation_usd"), sector, profile.get("country") or next((d.get("country") for d in own if d.get("country")), None),
                mark.get("announced"))
        except HTTPException:
            pass
    # Facts submitted by someone at the company (published only when their email is at the company's own domain),
    # and the key a signed-in visitor submits under. Shown labelled as the company's own, not verified.
    from src import company_web as _cw
    profile["claim_key"] = _cw.name_key(profile.get("name") or name)
    if _configured():
        try:
            r = await run_in_threadpool(_rpc_sync, "company_claims_for", {"p_name_key": profile["claim_key"]}, 10)
            if r.is_success and r.json():
                profile["company_submitted"] = r.json()
        except httpx.HTTPError as e:
            log.info("company claims unavailable: %s", e)
    # Units of each of the profile's currencies per US dollar, from the snapshot's official rates, so the compare
    # page can put companies reporting in different currencies on one basis.
    currencies = {c.upper() for c in ((profile.get("financials") or {}).get("currency"),
                                     (profile.get("market") or {}).get("currency")) if isinstance(c, str) and c}
    if currencies:
        try:
            fx = (await run_in_threadpool(_market_snapshot)).get("fx") or {}
            rates = {c: fx["rates"][c] for c in currencies if isinstance((fx.get("rates") or {}).get(c), (int, float))}
            if "USD" in currencies:
                rates["USD"] = 1.0
            if rates:
                profile["fx"] = {"per_usd": rates, "as_of": fx.get("as_of"), "source": "official rates (open.er-api.com)"}
        except HTTPException:
            pass
    _profile_cache[key] = (time.monotonic(), profile)
    return profile


_governance_cache: dict[str, dict] = {}


def _days_since(stamp: str) -> float:
    try:
        then = datetime.fromisoformat(str(stamp).replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - then).total_seconds() / 86400
    except (TypeError, ValueError):
        return 1e9


@router.get("/api/companies/governance")
async def company_governance(name: str = Query(..., min_length=1, max_length=120), ticker: Optional[str] = None,
                             country: Optional[str] = None, cik: Optional[int] = None,
                             exchange: Optional[str] = Query(None, max_length=8),
                             symbol: Optional[str] = Query(None, max_length=20)) -> dict:
    """The board, shareholders and subsidiaries read from the company's filed annual statements. Asked for after
    the profile, which arrives without them: reading takes several model passes, done once per filing and stored."""
    from src import company_web
    profile = await company(name, ticker, country, cik, exchange, symbol)
    if not profile.get("governance_pending"):
        return {"governance": profile.get("governance"), "pending_ocr": False}
    if not profile.get("governance_source"):
        # No exchange filing: read the company's own site and annual report now, while the user waits.
        from src import company_live
        site = (profile.get("web") or {}).get("website") or (profile.get("identity") or {}).get("website")
        result = await run_in_threadpool(company_live.read_now, profile["name"], site, profile.get("country_name"))
        await run_in_threadpool(company_live.store, profile["name"], result)
        profile.pop("governance_pending", None)
        gov = result.get("report")
        if gov:
            profile["governance"] = gov
            profile["sources"].append(gov.get("source", "Annual report").split(":")[0])
        if result.get("facts") or result.get("website"):
            profile["web"] = {**(profile.get("web") or {}), "website": result.get("website"),
                              "facts": {**((profile.get("web") or {}).get("facts") or {}), **(result.get("facts") or {})}}
        log.info("company live read %s: %s", profile["name"], result.get("timings"))
        own = private_financials({"financials": result.get("statements")}) if result.get("statements") else None
        return {"governance": gov, "pending_ocr": bool(result.get("report_scanned")), "web": profile.get("web"),
                "source": (gov or {}).get("source"), "financials": own}
    src = profile["governance_source"]
    gov = _governance_cache.get(src["url"])
    if gov is None:
        gov = await run_in_threadpool(company_profile._governance,
                                      {"source_url": src["url"], "source": src.get("source"), "filed": src.get("filed")},
                                      profile["name"])
    label = "Annual statements (governance)"
    pending = bool(gov and gov.get("pending_ocr"))
    if pending:                                          # a scan: the scheduled job reads it by OCR
        site = (profile.get("web") or {}).get("website") or (profile.get("identity") or {}).get("website")
        await run_in_threadpool(company_web.request, profile["name"], site, profile.get("country"), src["url"])
        gov = ((profile.get("web") or {}).get("facts") or {}).get("report")
        label = "Annual report (company website)"
    elif gov:
        _governance_cache[src["url"]] = gov
        await run_in_threadpool(company_web.store_filing, profile["name"], gov)
    profile.pop("governance_pending", None)             # the cached profile now carries the answer
    if gov:
        profile["governance"] = gov
        profile["sources"].append(label)
    return {"governance": gov, "pending_ocr": pending, "source": label if gov else None}


@router.get("/api/valuation/cost-of-equity")
async def valuation_cost_of_equity(country: str = Query(..., min_length=2, max_length=60)) -> dict:
    """A transparent cost of equity for valuing a company in this country (dollar and local currency)."""
    return market_risk.cost_of_equity(_country_or_404(country))


class EvidenceBody(BaseModel):
    company: str = Field(..., min_length=1, max_length=120)
    ticker: str = Field("", max_length=24)
    country: str = Field("", max_length=60)
    exchange: str = Field("", max_length=8)
    symbol: str = Field("", max_length=20)
    method: Literal["dcf", "ddm"] = "dcf"
    currency: str = Field("", max_length=3)
    period: str = Field("", max_length=10)
    source: str = Field("", max_length=1000)
    price: Optional[float] = None
    price_date: str = Field("", max_length=10)
    price_source: str = Field("", max_length=1000)
    shares: Optional[float] = None
    fcf: Optional[float] = None
    cash: Optional[float] = None
    debt: Optional[float] = None
    dividend_per_share: Optional[float] = None


@router.post("/api/valuation/evidence")
async def valuation_evidence(body: EvidenceBody) -> dict:
    """Checks each valuation input against the exchange's data, the parsed filing and the cited document."""
    import asyncio
    from src.engines import markets, valuation_evidence as ve
    if body.exchange and body.symbol:
        listing = markets.quote(await run_in_threadpool(_market_snapshot), body.exchange.lower(), body.symbol)
    else:
        listing = await run_in_threadpool(_listing_for, body.company, body.ticker or None, body.country or None)
    profile: dict = {}
    try:                                                # usually cached: the page has just loaded this profile
        profile = await asyncio.wait_for(company(name=body.company, ticker=body.ticker or None,
                                                 country=body.country or None, cik=None,
                                                 exchange=body.exchange or None, symbol=body.symbol or None), timeout=40)
    except (asyncio.TimeoutError, HTTPException):
        pass
    inputs = body.model_dump()
    return await run_in_threadpool(lambda: ve.check(inputs, listing, profile.get("financials"),
                                                    (profile.get("identity") or {}).get("website")))


@router.get("/api/valuation/model/seed")
async def valuation_model_seed(request: Request, name: str = Query(..., min_length=1, max_length=120),
                               ticker: Optional[str] = Query(None, max_length=24),
                               country: Optional[str] = Query(None, max_length=60)) -> dict:
    """Financial model inputs drafted from a company's profile: historicals, drivers, discount rate and peers."""
    import asyncio
    from src import plans
    from src.engines import financial_model as fm, markets
    try:
        profile = await asyncio.wait_for(company(name=name, ticker=ticker, country=country, cik=None, exchange=None,
                                                 symbol=None), timeout=40)
    except asyncio.TimeoutError:
        raise HTTPException(504, "The company profile took too long to load. Try again.") from None
    code = profile.get("country") if isinstance(profile.get("country"), str) else None
    coe = None
    if code:
        try:
            coe = market_risk.cost_of_equity(_country_or_404(code))
        except HTTPException:
            coe = None
    from src import model_peers
    from src.engines import financials as fin_mod
    profile = await run_in_threadpool(_with_statement_history, profile)
    snap = await run_in_threadpool(_market_snapshot)
    # The listing's own sector, as the screener names it, finds peers more reliably than the profile's wording.
    listing = profile.get("listing") or {}
    sector = listing.get("sector") or (profile.get("identity") or {}).get("sector")
    peers: list = markets.screener(snap, sector=sector, limit=60).get("rows", []) if sector else []
    rates = (snap.get("fx") or {}).get("rates") or {}
    chosen = model_peers.choose_peers(peers, profile)
    capital_peers = (await run_in_threadpool(lambda: model_peers.gather_peers(
        chosen, rates, _rpc_sync, fin_mod.yahoo_financials, listings=markets.enrich(snap),
        nse_fetch=model_peers.nse_statements)) if chosen else [])
    deal_sector = model_peers.deal_sector(" ".join(filter(None, [sector, (profile.get("identity") or {}).get("industry")])))
    precedents = model_peers.precedent_deals(deals(), deal_sector, code)
    currency = ((profile.get("financials") or {}).get("currency") or "").upper()
    usd_rate = 1.0 if currency == "USD" else rates.get(currency)
    try:
        seeded = await run_in_threadpool(lambda: fm.seed_from_profile(profile, coe, peers, capital_peers=capital_peers,
                                                                      precedent_deals=precedents, usd_rate=usd_rate))
    except fm.ModelError as e:
        raise HTTPException(422, str(e)) from None
    await plans.use_model_load(request)          # counted only when there was a model to load
    return seeded


def statement_exchange(profile: dict) -> Optional[str]:
    """"nse" or "ngx" for a company whose filings are read from those exchanges, from the listing, the profile's
    exchange name or, failing both, the host its filings are served from. Any other exchange gives None."""
    text = " ".join(str(x or "") for x in ((profile.get("listing") or {}).get("exchange"), profile.get("exchange"))).lower()
    if "nse" in text.split() or "nairobi" in text or "(nse)" in text:
        return "nse"
    if "ngx" in text or "nigerian exchange" in text or "nigerian stock" in text:
        return "ngx"
    hosts = " ".join(str(d.get("url") or "") for d in (profile.get("filings") or [])[:12]).lower()
    if "nse.co.ke" in hosts:
        return "nse"
    if "ngxgroup.com" in hosts:
        return "ngx"
    return None


def _fetch_public_pdf(url: str) -> bytes:
    """A PDF from a public https address: every hop must resolve to public addresses, redirects are followed by hand
    (at most three) and the file is capped, so the route cannot be pointed at the server's own network."""
    cur = url
    for _ in range(4):
        if urlparse(cur).scheme != "https" or not _public_host(cur):
            raise HTTPException(400, "Report links must be public https addresses.")
        try:
            with httpx.stream("GET", cur, headers={"User-Agent": "Mozilla/5.0 (compatible; DealIntelligence)"},
                              timeout=45, follow_redirects=False) as r:
                if r.status_code in (301, 302, 303, 307, 308) and r.headers.get("location"):
                    cur = str(httpx.URL(cur).join(r.headers["location"]))
                    continue
                if r.status_code != 200:
                    raise HTTPException(400, f"A report link answered {r.status_code}. Check that it opens a PDF.")
                buf = bytearray()
                for chunk in r.iter_bytes():
                    buf += chunk
                    if len(buf) > 30_000_000:
                        raise HTTPException(413, "A report is larger than 30 MB. Use the audited statements only.")
        except httpx.HTTPError:
            raise HTTPException(400, "A report link could not be downloaded. Check that it opens a PDF.") from None
        if not bytes(buf[:5]).startswith(b"%PDF"):
            raise HTTPException(400, "A report link did not return a PDF.")
        return bytes(buf)
    raise HTTPException(400, "A report link redirected too many times.")


class SeedReportsBody(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    currency: str = Field(..., min_length=3, max_length=3, pattern="^[A-Za-z]{3}$")
    urls: list[str] = Field(..., min_length=1, max_length=3)
    country: Optional[str] = Field(None, max_length=60)
    price: Optional[float] = Field(None, gt=0)
    shares: Optional[float] = Field(None, gt=0)


@router.post("/api/valuation/model/seed-reports")
async def valuation_model_seed_reports(request: Request, body: SeedReportsBody) -> dict:
    """Financial model inputs drafted from annual report PDFs the user names, for a company on an exchange the
    platform has no feed for. Each report gives two years, so three give four; scanned statement pages are read by
    OCR when an engine is installed. Newest report first."""
    import asyncio
    from src import plans
    from src.engines import financial_model as fm
    from src.engines.financials import statement_history
    pdfs: dict[str, bytes] = {}
    for i, url in enumerate(body.urls):
        pdfs[f"report://{i}"] = await run_in_threadpool(_fetch_public_pdf, url.strip())
    docs = [{"audited": True, "url": key, "filed": str(9 - i), "title": f"Annual report {i + 1}"} for i, key in enumerate(pdfs)]
    hist = await asyncio.wait_for(run_in_threadpool(lambda: statement_history(docs, fetch=pdfs.__getitem__, default_mult=1.0)), timeout=150)
    if not hist["annual"]:
        raise HTTPException(422, "No annual statements could be read from those reports.")
    currency = body.currency.upper()
    profile = {"name": body.name.strip(), "country": body.country,
               "market": {"price": body.price, "currency": currency, **({"shares_outstanding": body.shares} if body.shares else {})},
               "financials": {"annual": hist["annual"], "currency": currency, "period": {"end": max(hist["annual"]), "months": 12},
                              "source": f"Annual reports supplied by the user ({sum(1 for d in hist['documents'] if d.get('read'))} read)"}}
    coe = None
    if body.country:
        try:
            coe = market_risk.cost_of_equity(_country_or_404(body.country))
        except HTTPException:
            coe = None
    snap = await run_in_threadpool(_market_snapshot)
    rates = (snap.get("fx") or {}).get("rates") or {}
    usd_rate = 1.0 if currency == "USD" else rates.get(currency)
    try:
        seeded = await run_in_threadpool(lambda: fm.seed_from_profile(profile, coe, [], usd_rate=usd_rate))
    except fm.ModelError as e:
        raise HTTPException(422, str(e)) from None
    seeded.setdefault("notes", []).append("Peers and precedent deals are not loaded for a company drafted from its own reports: "
                                          "beta is the sector average until you add comparables.")
    await plans.use_model_load(request)
    return seeded


def _with_statement_history(profile: dict) -> dict:
    """For a Nairobi or Lagos listing, several years of statements from the filings (up to three audited annual
    results and the interim since), in place of the single filing the profile reads. Unchanged when fewer than two
    years can be read."""
    from src.engines import financials as fin_mod
    docs = profile.get("filings") or []
    exchange = statement_exchange(profile)
    if exchange not in ("nse", "ngx") or not docs:
        return profile
    try:
        hist = fin_mod.statement_history(docs, default_mult=1e6 if exchange == "nse" else 1.0)
    except Exception as e:                       # noqa: BLE001 - the single-filing profile still stands
        log.warning("statement history unavailable: %s", e)
        return profile
    if len(hist["annual"]) < 2:
        return profile
    fin = dict(profile.get("financials") or {})
    read = [d for d in hist["documents"] if d.get("read")]
    fin.update({"annual": hist["annual"], "interim": hist["interim"], "documents": hist["documents"],
                "currency": fin.get("currency") or ("KES" if exchange == "nse" else "NGN"),
                "period": {"end": max(hist["annual"]), "months": 12},
                "source": f"Results filed with {'NSE Kenya' if exchange == 'nse' else 'NGX'} ({len(read)} filings read)"})
    return {**profile, "financials": fin}


# The parts of the model that Pro, Team and Institutional add; Free runs everything else.
_ADVANCED_MODEL_PARTS = ("monte_carlo", "lbo", "bank")


@router.post("/api/valuation/model")
async def valuation_model(request: Request, body: dict = Body(...)) -> dict:
    """The full financial model: three statements, WACC, DCF, bridge, sensitivities, scenarios, simulation,
    comparables, LBO and checks. On Free, the simulation, LBO and bank model are left out and listed as locked."""
    from src import plans
    from src.engines import financial_model as fm
    locked: list[str] = []
    if not await plans.model_access(request):
        body = dict(body)
        if (body.get("monte_carlo") or {}).get("runs", 1000) not in (0, "0"):
            locked.append("monte_carlo")
        body["monte_carlo"] = {**(body.get("monte_carlo") or {}), "runs": 0}
        for part in ("lbo", "bank"):
            if isinstance(body.get(part), dict) and body[part].get("enabled", True):
                locked.append(part)
            body[part] = None
    try:
        out = await run_in_threadpool(fm.build, body)
    except fm.ModelError as e:
        raise HTTPException(422, str(e)) from None
    out["locked"] = locked
    return out


@router.post("/api/valuation/model/xlsx")
async def valuation_model_xlsx(request: Request, body: dict = Body(...)) -> Response:
    """The financial model as an Excel workbook with live formulas (Pro and Team)."""
    import re as _re
    from src import plans
    from src.engines import financial_model as fm, model_workbook
    await plans.check_model_export(request)
    try:
        data = await run_in_threadpool(model_workbook.build_workbook, body)
    except fm.ModelError as e:
        raise HTTPException(422, str(e)) from None
    name = _re.sub(r"[^A-Za-z0-9]+", "-", str(body.get("company") or "company")).strip("-")[:60] or "company"
    return Response(data, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="{name}-financial-model.xlsx"',
                             "Cache-Control": "private, no-store"})


@router.get("/api/valuation")
async def valuation(company: str = Query(..., min_length=1, max_length=120)) -> dict:
    return market_risk.valuation_view(company, deals())


# ── Research (rate-limited: shares the daily analysis allowance) ──────────────

class ResearchBody(BaseModel):
    question: str = Field(..., min_length=5, max_length=500)

    @field_validator("question")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip()


class ResultFeedbackBody(BaseModel):
    result_type: Literal["brief", "research", "country_report", "sector_report"]
    result_id: uuid.UUID
    category: Literal[
        "incorrect_signal", "wrong_company", "missed_event",
        "unsupported_claim", "outdated_data", "other",
    ]
    note: str = Field("", max_length=1000)

    @field_validator("note")
    @classmethod
    def strip_note(cls, value: str) -> str:
        return value.strip()


async def per_client_daily(request: Request) -> int:
    """Paid accounts' monthly allowance is their only limit, with no daily cap on top. Free accounts and other callers
    keep the per-visitor daily cap, so a few free users cannot use up the service-wide daily ceiling (GLOBAL_DAILY,
    which guards model cost) that paying customers rely on."""
    from src import plans, request_identity
    user = request_identity.account(request)
    if not user:
        return PER_VISITOR_DAILY
    try:
        plan = (await plans.limits(user)).get("plan")
    except HTTPException:
        return PER_VISITOR_DAILY
    return PER_VISITOR_DAILY if plan in (None, "free") else 1_000_000


async def _reserve(request: Request, label: str) -> int:
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await client.post(f"{SUPABASE_URL}/rest/v1/rpc/start_run", headers=_headers(), json={
            "secret": API_SECRET, "p_client_hash": _client_hash(request), "p_company": label[:120], "p_ticker": None,
            "per_client_daily": await per_client_daily(request), "global_daily": GLOBAL_DAILY})
    if r.status_code != 200:
        if "client_limit" in r.text:
            from src import plans, request_identity
            await plans.record(request_identity.account(request), "limit_ai_day")
            raise HTTPException(429, f"You have used today's {PER_VISITOR_DAILY} free briefs and research runs. The limit "
                                     "resets at 00:00 UTC; Pro has no daily limit.")
        if "global_limit" in r.text:
            raise HTTPException(429, "The service has reached today's capacity. Try again tomorrow.")
        raise HTTPException(503, "The service is busy. Try again shortly.")
    return int(r.json())


async def _finish(run_id: int) -> None:
    async with httpx.AsyncClient(timeout=15) as client:
        await _rpc(client, "finish_research", {"p_run_id": run_id})


@router.post("/api/research")
async def research(body: ResearchBody, request: Request) -> dict:
    from src import plans
    await plans.use_ai(request)                      # one of the plan's monthly AI runs
    run_id = await _reserve(request, f"[research] {body.question}")
    try:
        result = await run_in_threadpool(research_mod.research, body.question, deals(), events())
    finally:
        await _finish(run_id)

    # Store the completed result behind an unguessable UUID so recipients can read it
    # without an account. Running another research query still goes through plans.use_ai.
    result_id = str(uuid.uuid4())
    shared = {**result, "result_id": result_id, "shareable": True,
              "researched_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if _configured():
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                saved = await _rpc(client, "save_shared_research", {
                    "p_id": result_id, "p_result": shared,
                })
            if saved.status_code != 200:
                log.warning("shared research save failed: %s %s", saved.status_code, saved.text[:300])
                shared["shareable"] = False
        except Exception:
            log.exception("shared research save failed")
            shared["shareable"] = False
    else:
        shared["shareable"] = False
    return shared


@router.get("/api/shared-research/{result_id}")
async def get_shared_research(result_id: str) -> dict:
    try:
        parsed_id = uuid.UUID(result_id)
    except ValueError:
        raise HTTPException(404, "Shared research not found.")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        response = await _rpc(client, "get_shared_research", {"p_id": str(parsed_id)})
    if response.status_code != 200:
        log.error("get_shared_research failed: %s %s", response.status_code, response.text[:300])
        raise HTTPException(502, "Shared research is temporarily unavailable.")
    saved = response.json()
    if not isinstance(saved, dict) or not saved:
        raise HTTPException(404, "Shared research not found or its link has expired.")
    from src.engines import shared_research
    return shared_research.public_view(saved)      # contacts redacted, scraped markup cleaned, audit fields left out


@router.post("/api/reports/country/{code}")
async def country_report(code: str, request: Request) -> dict:
    c = _country_or_404(code)
    run_id = await _reserve(request, f"[report] country {c.iso2}")
    try:
        result = await run_in_threadpool(research_mod.country_report, c.iso2, deals(), events())
    finally:
        await _finish(run_id)
    return {**result, "result_id": str(uuid.uuid4())}


_FULL_REPORTS: dict[str, tuple[float, dict]] = {}
_FULL_REPORT_TTL = 600


async def _full_country_report(c: ac.Country) -> dict:
    """The data-driven country report, built by rule from the datasets the Countries page already uses. It is cached for
    ten minutes so the page, the PDF and the CSV tables of one request are the same report."""
    hit = _FULL_REPORTS.get(c.iso2)
    if hit and time.time() - hit[0] < _FULL_REPORT_TTL:
        return hit[1]
    from src.engines import country_intelligence as ci
    from src.engines import country_report as full_report
    ds, es = deals(), events()
    dashboard = await _country_dashboard(c, ds, await _country_parts([c.iso2]))
    risk = await run_in_threadpool(country_risk.assess, c)
    current = await run_in_threadpool(country_risk.current_macro_signals, c)
    intel = await run_in_threadpool(ci.build, c.iso2, c.iso3, ds, es, risk, current, dashboard)
    cdeals = deals_mod.search(ds, country=c.iso2, limit=max(len(ds), 1))
    report = await run_in_threadpool(full_report.build, c, intel, risk, cdeals, current)
    _FULL_REPORTS[c.iso2] = (time.time(), report)
    return report


@router.get("/api/reports/country/{code}/full")
async def country_full_report(code: str, request: Request) -> dict:
    c = _country_or_404(code)
    run_id = await _reserve(request, f"[report] full country {c.iso2}")
    try:
        report = await _full_country_report(c)
    finally:
        await _finish(run_id)
    return {"title": report["title"], "generated": report["generated"], "blocks": report["blocks"],
            "screening": report["screening"], "tables": sorted(report["tables"]), "pdf_available": _pdf_available()}


def _pdf_available() -> bool:
    try:
        import reportlab  # noqa: F401
        return True
    except ImportError:
        return False


@router.get("/api/reports/country/{code}/pdf")
async def country_full_report_pdf(code: str, request: Request) -> Response:
    from src.engines import report_pdf
    c = _country_or_404(code)
    run_id = await _reserve(request, f"[report] full country pdf {c.iso2}")
    try:
        report = await _full_country_report(c)
        data = await run_in_threadpool(report_pdf.render, report)
    except ImportError:
        raise HTTPException(503, "PDF export is not available on this server. The page and the CSV tables are.")
    finally:
        await _finish(run_id)
    return Response(data, media_type="application/pdf",
                    headers={"Content-Disposition": f'attachment; filename="{c.iso2.lower()}-country-report-{report["generated"]}.pdf"',
                             "Cache-Control": "no-store, private"})


@router.get("/api/reports/country/{code}/csv/{name}")
async def country_full_report_csv(code: str, name: str, request: Request) -> Response:
    from src.engines import report_pdf
    c = _country_or_404(code)
    run_id = await _reserve(request, f"[report] full country csv {c.iso2}")
    try:
        report = await _full_country_report(c)
    finally:
        await _finish(run_id)
    rows = report["tables"].get(name)
    if rows is None:
        raise HTTPException(404, "Unknown table.")
    return Response(report_pdf.csv_bytes(rows), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{c.iso2.lower()}-{re.sub(r"[^a-z_]", "", name)}-{report["generated"]}.csv"',
                             "Cache-Control": "no-store, private"})


@router.post("/api/reports/sector/{sector}")
async def sector_report(sector: str, request: Request, country: Optional[str] = None) -> dict:
    if sector not in {s for s, _ in deals_mod.SECTORS}:
        raise HTTPException(404, "Unknown sector.")
    country = _country_or_404(country).iso2 if country else None
    run_id = await _reserve(request, f"[report] sector {sector} {country or ''}")
    try:
        result = await run_in_threadpool(research_mod.sector_report, sector, deals(), events(), country)
    finally:
        await _finish(run_id)
    return {**result, "result_id": str(uuid.uuid4())}


@router.post("/api/feedback", status_code=201)
async def submit_result_feedback(body: ResultFeedbackBody, request: Request) -> dict:
    if not _configured():
        raise HTTPException(503, "Feedback is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "submit_result_feedback", {
            "p_client_hash": _client_hash(request),
            "p_result_type": body.result_type,
            "p_result_id": str(body.result_id),
            "p_category": body.category,
            "p_note": body.note,
        })
    if not r.is_success:
        if "feedback_limit" in r.text:
            raise HTTPException(429, "Feedback limit reached. Please try again tomorrow.")
        log.error("submit_result_feedback failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "Feedback could not be saved.")
    return {"id": r.json(), "status": "received"}


@router.post("/api/admin/feedback")
async def admin_feedback(request: Request) -> dict:
    import hmac
    try:
        body = await request.json()
    except ValueError:
        body = {}
    key = str(body.get("key", ""))
    if not (ADMIN_KEY and _configured() and hmac.compare_digest(key, ADMIN_KEY)):
        raise HTTPException(status_code=401, detail="Wrong key")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "list_result_feedback", {"p_limit": 100})
    if not r.is_success:
        log.error("list_result_feedback failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "Feedback is unavailable.")
    return {"items": r.json()}


@router.post("/api/admin/feedback/{feedback_id}/review")
async def review_result_feedback(feedback_id: str, request: Request) -> dict:
    import hmac
    try:
        body = await request.json()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid request body.")
    try:
        parsed_id = uuid.UUID(feedback_id)
    except ValueError:
        raise HTTPException(status_code=404, detail="Feedback not found.")
    key = str(body.get("key", ""))
    if not (ADMIN_KEY and _configured() and hmac.compare_digest(key, ADMIN_KEY)):
        raise HTTPException(status_code=401, detail="Wrong key")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "review_result_feedback", {"p_feedback_id": str(parsed_id)})
    if not r.is_success:
        log.error("review_result_feedback failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "Feedback could not be updated.")
    return {"reviewed": r.json() is True}


# ── Watchlists and alerts ─────────────────────────────────────────────────────

class WatchlistBody(BaseModel):
    name: str = Field("Watchlist", max_length=80)
    companies: list[str] = Field(default_factory=list, max_length=50)
    countries: list[str] = Field(default_factory=list, max_length=54)
    signal_types: list[str] = Field(default_factory=list, max_length=8)
    include_deals: bool = True
    webhook_url: Optional[str] = Field(None, max_length=500)
    delivery_frequency: Literal["daily", "weekly"] = "daily"

    @field_validator("companies")
    @classmethod
    def clean_companies(cls, v: list[str]) -> list[str]:
        return [c.strip()[:80] for c in v if c.strip()]

    @field_validator("countries")
    @classmethod
    def clean_countries(cls, v: list[str]) -> list[str]:
        out = []
        for code in v:
            c = ac.get(code)
            if c is None:
                raise ValueError(f"unknown country code {code}")
            out.append(c.iso2)
        return out



class AlertReviewBody(BaseModel):
    alert_key: str = Field(..., min_length=3, max_length=300)
    state: Literal["unreviewed", "reviewed", "dismissed"]

    @field_validator("alert_key")
    @classmethod
    def validate_alert_key(cls, value: str) -> str:
        if not re.match(r"^(event|deal|price):.+$", value):
            raise ValueError("alert_key must start with event:, deal: or price:")
        return value


def _watch_link(wl_id: str) -> str:
    return f"{APP_URL}/watchlists/{wl_id}" if APP_URL else f"/watchlists/{wl_id}"


@router.post("/api/watchlists")
async def create_watchlist(body: WatchlistBody, request: Request) -> dict:
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    if not (body.companies or body.countries):
        raise HTTPException(422, "Add at least one company or country.")
    if not watch.valid_webhook(body.webhook_url) or (body.webhook_url and not _public_host(body.webhook_url)):
        raise HTTPException(422, "Webhooks must be https URLs on a public host.")
    from src import plans
    owner = await plans.check_alert_slot(request)    # the plan's alert allowance
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "create_watchlist", {
            "p_client_hash": _client_hash(request), "p_name": body.name, "p_companies": body.companies,
            "p_countries": body.countries, "p_signal_types": body.signal_types, "p_include_deals": body.include_deals,
            "p_webhook_url": body.webhook_url, "p_delivery_frequency": body.delivery_frequency})
    if r.status_code != 200:
        if "watchlist_limit" in r.text:
            raise HTTPException(429, "You have created the maximum of 20 watchlists.")
        raise HTTPException(503, "The watchlist could not be saved.")
    wl_id = r.json()
    if owner:
        async with httpx.AsyncClient(timeout=10) as client:
            await _rpc(client, "set_watchlist_owner", {"p_id": wl_id, "p_user": owner})
    return {"id": wl_id, "url": _watch_link(wl_id), "feed": f"/api/watchlists/{wl_id}/feed.xml"}


async def _get_watchlist(wl_id: str) -> dict:
    try:
        uuid.UUID(wl_id)
    except ValueError:
        raise HTTPException(404, "Watchlist not found.")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "get_watchlist", {"p_id": wl_id})
    if not r.is_success:
        log.error("get_watchlist failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "The watchlist could not be loaded.")
    rows = r.json()
    if not rows:
        raise HTTPException(404, "Watchlist not found.")
    wl = rows[0]
    wl.pop("client_hash", None)
    wl.pop("deleted_at", None)
    return wl


@router.get("/api/watchlists/{wl_id}")
async def get_watchlist(wl_id: str, since: Optional[str] = None) -> dict:
    wl = await _get_watchlist(wl_id)
    since = since or (date.today() - timedelta(days=90)).isoformat()
    alerts = watch.matches(wl, events(), deals(), since=since)
    if wl.get("price_move_pct"):
        quotes, venues = await run_in_threadpool(_daily_quotes)
        alerts = watch.price_moves(wl, quotes, venues) + alerts
    return {"watchlist": wl, "alerts": alerts, "quality": watch.quality_metrics(alerts)}


@router.get("/api/watchlists/{wl_id}/reviews")
async def list_watchlist_reviews(wl_id: str) -> dict:
    await _get_watchlist(wl_id)
    async with httpx.AsyncClient(timeout=15) as client:
        response = await _rpc(client, "list_watchlist_reviews", {"p_id": wl_id})
    if not response.is_success:
        log.warning("list_watchlist_reviews failed: %s %s", response.status_code, response.text[:300])
        raise HTTPException(502, "Alert review state could not be loaded.")
    return {"reviews": response.json() or []}


@router.post("/api/watchlists/{wl_id}/reviews")
async def save_watchlist_review(wl_id: str, body: AlertReviewBody) -> dict:
    await _get_watchlist(wl_id)
    async with httpx.AsyncClient(timeout=15) as client:
        response = await _rpc(client, "upsert_watchlist_review", {
            "p_id": wl_id, "p_alert_key": body.alert_key, "p_state": body.state
        })
    if not response.is_success:
        log.warning("upsert_watchlist_review failed: %s %s", response.status_code, response.text[:300])
        raise HTTPException(502, "Alert review state could not be saved.")
    return {"saved": True, "alert_key": body.alert_key, "state": body.state}


@router.get("/api/watchlists/{wl_id}/feed.xml")
async def watchlist_feed(wl_id: str) -> Response:
    wl = await _get_watchlist(wl_id)
    since = (date.today() - timedelta(days=90)).isoformat()
    xml = watch.rss(wl, watch.matches(wl, events(), deals(), since=since), _watch_link(wl_id))
    return Response(xml, media_type="application/rss+xml")


@router.get("/api/watchlists/{wl_id}/delivery")
async def watchlist_delivery_history(wl_id: str) -> dict:
    await _get_watchlist(wl_id)
    async with httpx.AsyncClient(timeout=15) as client:
        response = await _rpc(client, "watchlist_delivery_history", {"p_id": wl_id})
    if not response.is_success:
        log.warning("watchlist_delivery_history failed: %s %s", response.status_code, response.text[:300])
        raise HTTPException(502, "Delivery history could not be loaded.")
    return {"deliveries": response.json() or []}


class WebhookTestBody(BaseModel):
    url: str = Field(..., min_length=10, max_length=500)
    name: str = Field("Your watchlist", max_length=80)


_webhook_tests: dict[str, list[float]] = {}


@router.post("/api/webhooks/test")
async def test_webhook(body: WebhookTestBody, request: Request) -> dict:
    """Send a clearly marked sample alert to a webhook, so Slack, Teams, Discord or Google Chat setup can be
    checked before saving. At most 5 tests a minute per visitor."""
    now = time.monotonic()
    caller = _client_hash(request)
    recent = [t for t in _webhook_tests.get(caller, []) if now - t < 60]
    if len(recent) >= 5:
        raise HTTPException(429, "Too many test messages. Wait a minute and try again.")
    _webhook_tests[caller] = recent + [now]
    if len(_webhook_tests) > 2000:
        _webhook_tests.clear()
    url = body.url.strip()
    if not watch.valid_webhook(url) or not await run_in_threadpool(_public_host, url):
        raise HTTPException(422, "Webhooks must be https URLs on a public host.")
    wl = {"id": "test", "name": body.name.strip() or "Your watchlist"}
    alerts = chat_formats.sample_alerts()
    link = f"{APP_URL}/watchlists" if APP_URL else "https://deal-intelligence.app/watchlists"
    payload = chat_formats.payload(url, wl, alerts, link, watch.webhook_payload(wl, alerts, link))
    result = await watch.deliver_webhook(url, payload, "deal-intel-test-" + uuid.uuid4().hex[:24])
    kind = chat_formats.destination(url)
    return {"delivered": bool(result["delivered"]), "destination": kind, "label": chat_formats.LABELS[kind],
            "status_code": result.get("status_code"), "error": result.get("error")}


@router.delete("/api/watchlists/{wl_id}")
async def delete_watchlist(wl_id: str) -> dict:
    await _get_watchlist(wl_id)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "remove_watchlist", {"p_id": wl_id})
    if not r.is_success:
        log.error("remove_watchlist failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "The watchlist could not be deleted.")
    return {"deleted": True}


def _unsubscribe_page(title: str, body: str, form_token: Optional[str] = None) -> Response:
    import html as _html
    form = ""
    if form_token:
        form = ('<form method="post"><input type="hidden" name="token" value="' + _html.escape(form_token) + '">'
                '<button type="submit" style="background:#0f172a;color:#fff;border:0;border-radius:6px;'
                'padding:10px 16px;font-size:15px;cursor:pointer">Stop these emails</button></form>')
    page = ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" '
            'content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">'
            f'<title>{_html.escape(title)}</title></head><body style="font-family:-apple-system,Segoe UI,Roboto,'
            'Helvetica,Arial,sans-serif;max-width:520px;margin:64px auto;padding:0 16px;color:#0f172a;line-height:1.5">'
            f'<h1 style="font-size:22px">{_html.escape(title)}</h1><p>{_html.escape(body)}</p>{form}</body></html>')
    return Response(page, media_type="text/html", headers={"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"})


@router.get("/api/watchlists/email/unsubscribe")
async def watchlist_email_unsubscribe_page(token: str = "") -> Response:
    # A GET only asks for confirmation, so link scanners in mail systems cannot unsubscribe anyone.
    if not re.fullmatch(r"[0-9a-f]{64}", token or ""):
        return _unsubscribe_page("Link not recognised", "This unsubscribe link is incomplete or invalid.")
    return _unsubscribe_page("Stop watchlist emails?",
                             "You will no longer receive alert emails for this watchlist. You can turn them back on "
                             "from the watchlist page at any time.", form_token=token)


@router.post("/api/watchlists/email/unsubscribe")
async def watchlist_email_unsubscribe(request: Request, token: str = "") -> Response:
    # Handles both the confirmation form and the one-click unsubscribe that mail clients send (RFC 8058).
    if not token:
        from urllib.parse import parse_qs
        body = (await request.body())[:2048].decode("utf-8", "replace")
        token = (parse_qs(body).get("token") or [""])[0]
    if not re.fullmatch(r"[0-9a-f]{64}", token or ""):
        return _unsubscribe_page("Link not recognised", "This unsubscribe link is incomplete or invalid.")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "unsubscribe_watchlist_email", {"p_token": token})
    if not r.is_success:
        log.error("unsubscribe_watchlist_email failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(502, "Could not update your email preferences. Please try again.")
    rows = r.json() or []
    if not rows:
        return _unsubscribe_page("Link not recognised", "This unsubscribe link is no longer valid.")
    return _unsubscribe_page("You are unsubscribed",
                             f"Alert emails for \"{rows[0].get('watchlist_name') or 'this watchlist'}\" have stopped.")


def _public_host(url: str) -> bool:
    """Every address the webhook host resolves to is public (blocks DNS names pointing inside)."""
    host = urlparse(url).hostname
    if not host:
        return False
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except socket.gaierror:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


# ── Live measurements: outcome counts and observations, refreshed at most hourly ──

_LIVE_TTL = 3600
_live_loaded_at = 0.0
_live_stats: Optional[dict] = None


async def refresh_live(client: httpx.AsyncClient, force: bool = False) -> Optional[dict]:
    """Pull live outcome counts (per-market calibration) and observations (pooled into the measured
    tables) so confidence and expected moves follow what the market has done since the backtest."""
    global _live_loaded_at, _live_stats
    if not _configured() or (not force and _live_loaded_at and time.monotonic() - _live_loaded_at < _LIVE_TTL):
        return _live_stats
    from src.engines import measured
    from src.engines.adaptive_calibration import set_outcome_stats
    try:
        r1 = await _rpc(client, "outcome_stats", {})
        r2 = await _rpc(client, "outcome_rows", {})
    except httpx.HTTPError as e:
        log.warning("live outcomes unavailable: %s", e)
        return _live_stats
    if r1.status_code == 200:
        _live_stats = r1.json() or {}
        set_outcome_stats(_live_stats)
    if r2.status_code == 200:
        measured.set_live(r2.json() or [])
    if r1.status_code == 200 and r2.status_code == 200:
        _live_loaded_at = time.monotonic()
    return _live_stats


def _measured_summary() -> dict:
    from src.engines import measured
    t = measured.load()
    return {"source": t.get("source"), "period": t.get("period"), "overall_confirmation": t.get("overall_confirmation"),
            "backtest_observations": t.get("backtest_observations", 0), "live_observations": t.get("live_observations", 0),
            "live_updated_at": t.get("live_updated_at"), "backtest": _backtest_freshness()}


def _backtest_freshness() -> Optional[dict]:
    """When the backtest behind the measured figures ran, over what, and when it runs next."""
    from src.engines.evaluation_report import next_refresh
    r = _read_json(Path(__file__).resolve().parents[1] / "docs" / "evaluation_report.json") or {}
    d = r.get("design") or {}
    if not d:
        return None
    return {"generated_at": r.get("generated_at"), "start": d.get("start"), "end": d.get("end"),
            "companies": d.get("companies"), "universe_size": d.get("universe_size"),
            "not_yet_run": d.get("not_yet_run", 0),
            "schedule": (r.get("refresh") or {}).get("schedule", "monthly, on the 2nd (UTC)"),
            "next": next_refresh(datetime.now(timezone.utc).date()).isoformat()}


# ── Market pulse (public site) ───────────────────────────────────────────────

# ── Owner-only usage counts ──────────────────────────────────────────────────

ADMIN_KEY = os.environ.get("DEAL_INTEL_ADMIN_KEY", "")
_VISITOR = re.compile(r"^[a-z0-9]{8,40}$")
# Where a session landed from: the referring site's host (never a full URL) and campaign tags.
_REFERRER_HOST = re.compile(r"^[a-z0-9.-]{1,100}$")
_UTM_VALUE = re.compile(r"^[A-Za-z0-9._+-]{1,60}$")
_EVENT_ID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_PRODUCT_ACTIONS = {
    "deals_loaded", "investors_loaded", "events_loaded", "risk_data_loaded",
    "company_data_loaded", "watchlists_used", "brief_opened", "performance_data_loaded",
    "deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression",
}


@router.post("/api/track")
async def track_visit(request: Request) -> dict:
    """Record a page view or successful app feature response from the site's beacon."""
    try:
        body = json.loads((await request.body())[:1000] or b"{}")
        visitor = str(body.get("v", ""))
        path = str(body.get("p", ""))
        action = str(body.get("a", ""))
        target_id = str(body.get("t", ""))[:160]
        event_id = str(body.get("e", ""))
        source = {k: str(body.get(k) or "") for k in ("r", "us", "um", "uc")}
        context_raw = body.get("c", "{}")
        context = json.loads(context_raw) if isinstance(context_raw, str) else context_raw
    except (ValueError, AttributeError):
        return {"ok": False}
    if not (_configured() and _VISITOR.fullmatch(visitor)):
        return {"ok": False}
    if path and not (path.startswith("/") and len(path) <= 200):
        return {"ok": False}
    if action and action not in _PRODUCT_ACTIONS:
        return {"ok": False}
    if not path and not action:
        return {"ok": False}
    if context is None or not isinstance(context, dict) or len(json.dumps(context)) > 1200:
        return {"ok": False}
    if target_id and any(ord(ch) < 32 for ch in target_id):
        return {"ok": False}
    async with httpx.AsyncClient(timeout=10) as client:
        if path:
            r = await _rpc(client, "log_visit_with_source", {
                "p_visitor": visitor, "p_path": path.split("?")[0],
                "p_referrer": source["r"].lower() if _REFERRER_HOST.fullmatch(source["r"].lower()) else None,
                **{f"p_utm_{name}": source[k] if _UTM_VALUE.fullmatch(source[k]) else None
                   for k, name in (("us", "source"), ("um", "medium"), ("uc", "campaign"))},
            })
            if not r.is_success:
                return {"ok": False}
        if action:
            r = await _rpc(client, "log_product_action", {"p_visitor": visitor, "p_action": action})
            if not r.is_success:
                return {"ok": False}
            if action in {"deal_search_submitted", "deal_opened", "research_submitted", "market_brief_opened", "deal_impression"}:
                r = await _rpc(client, "log_behavioral_event", {
                    "p_event_type": action,
                    "p_visitor": visitor,
                    "p_target_id": target_id or None,
                    "p_context": context,
                    # A malformed id from an old or misbehaving client must not reject the event.
                    "p_event_id": event_id if _EVENT_ID.fullmatch(event_id) else None,
                })
                if not r.is_success:
                    return {"ok": False}
    return {"ok": r.is_success}


@router.post("/api/admin/stats")
async def admin_stats(request: Request) -> dict:
    """Visits and product users for the owner's page; needs DEAL_INTEL_ADMIN_KEY in the JSON body."""
    import hmac
    try:
        body = await request.json()
    except ValueError:
        body = {}
    key = str(body.get("key", ""))
    if not (ADMIN_KEY and _configured() and hmac.compare_digest(key, ADMIN_KEY)):
        raise HTTPException(status_code=401, detail="Wrong key")
    visitor = body.get("visitor")
    if visitor is not None and (not isinstance(visitor, str) or not _VISITOR.fullmatch(visitor)):
        raise HTTPException(status_code=422, detail="Invalid browser ID")
    days = max(1, min(int(body.get("days", 30) or 30), 365))
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "visit_stats", {
            "p_days": days, "p_excluded_visitor": visitor,
            "p_excluded_client_hash": _client_hash(request),
        })
        if not r.is_success:
            raise HTTPException(status_code=502, detail="Stats unavailable")
        stats = r.json()
        behavioral = await _rpc(client, "behavioral_signal_stats", {"p_days": days})
        stats["behavioral_signals"] = behavioral.json() if behavioral.is_success else {"status": "unavailable"}
        funnel = await _rpc(client, "plan_funnel", {"p_days": days})
        stats["plan_funnel"] = funnel.json() if funnel.is_success else {"status": "unavailable"}
        return stats


class PlanEventBody(BaseModel):
    event: Literal["see_plans"]
    source: str = Field("", max_length=40, pattern=r"^[a-z0-9_-]*$")


@router.post("/api/plan-event")
async def plan_event(body: PlanEventBody, request: Request) -> dict:
    """The app notes that a signed-in account opened the plans (from a limit message or a Pro label). Only that one
    event is accepted from the browser; limits, checkouts and payments are recorded by the server itself."""
    from src import plans, request_identity
    await plans.record(request_identity.account(request), body.event, body.source or None)
    return {"ok": True}


@router.post("/api/admin/plan")
async def admin_plan(request: Request) -> Response:
    """Move an account to another plan from the owner's page; needs DEAL_INTEL_ADMIN_KEY."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict) or not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    email, plan = str(body.get("email") or "").strip(), str(body.get("plan") or "").strip()
    if not email or len(email) > 320 or not re.fullmatch(r"[a-z_]{2,30}", plan):
        raise HTTPException(status_code=422, detail="Give an account email and a plan.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_plan", {"p_email": email, "p_plan": plan})
    if not r.is_success:
        if "unknown_plan" in r.text or "unknown_account" in r.text:
            raise HTTPException(status_code=404, detail="That account or plan does not exist.")
        log.error("admin_set_plan failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The plan could not be changed.")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


_EMAIL_RE = re.compile(r"[^@\s]{1,64}@[^@\s]{1,255}")
_RENEWING = ("active", "attention")


async def _admin_body(request: Request) -> dict:
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict) or not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    return body


async def _account_lookup(client: httpx.AsyncClient, email: str) -> dict:
    if not _EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=422, detail="Give the account's email address.")
    r = await _rpc(client, "admin_account_lookup", {"p_email": email})
    if not r.is_success:
        if "unknown_account" in r.text:
            raise HTTPException(status_code=404, detail="No account with that email.")
        log.error("admin_account_lookup failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The account could not be read.")
    return r.json()


async def _stop_paid_renewal(client: httpx.AsyncClient, account: dict) -> Optional[str]:
    """Cancel the account's Paystack renewal if one is running: 'cancelled', or None when nothing was renewing."""
    if account.get("subscription_status") not in _RENEWING or not account.get("subscription_code"):
        return None
    from src import billing
    if not billing.secret_key():
        raise HTTPException(status_code=503, detail="Paystack is not configured, so the paid subscription cannot be cancelled.")
    await billing.stop_renewal(client, account["subscription_code"], account.get("email_token"))
    return "cancelled"


def private_financials(facts: dict) -> Optional[dict]:
    """The financials a profile shows for a company with no exchange statements: its own published statements, else
    its UK holding company's accounts filed at Companies House."""
    stmt = facts.get("financials")
    if stmt and stmt.get("items"):
        return {**stmt, "source": "Statements published on the company's website",
                "filed": (stmt.get("period") or {}).get("end")}
    uk = facts.get("uk_accounts")
    if uk and uk.get("items"):
        return {**uk, "source": f"Accounts of its {uk.get('relation') or 'UK company'} filed at Companies House "
                                f"({uk.get('company_name')}, {uk.get('company_number')})"}
    return None


_homes_cache: dict = {"at": 0.0, "rows": []}


async def investor_homes(fresh: bool = False) -> list[dict]:
    """The investor_homes rows (owner-set and article-found countries), cached five minutes; [] if unavailable."""
    import time
    if not fresh and time.monotonic() - _homes_cache["at"] < 300:
        return _homes_cache["rows"]
    rows: list[dict] = []
    if _configured():
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                r = await _rpc(client, "investor_homes_all", {})
            if r.status_code == 200 and isinstance(r.json(), list):
                rows = r.json()
        except (httpx.HTTPError, ValueError):
            rows = _homes_cache["rows"]
    _homes_cache.update(at=time.monotonic(), rows=rows)
    return rows


@router.post("/api/admin/investor-homes")
async def admin_investor_homes(request: Request) -> Response:
    """The review list: investors with no known home country (most frequent first) and the countries already set."""
    await _admin_body(request)
    from src.engines import investor_origin
    rows = await investor_homes(fresh=True)
    investor_origin.use_homes(rows)
    since = (datetime.now(timezone.utc).date() - timedelta(days=365)).isoformat()
    recent = [d for d in deals() if (d.get("announced") or "") >= since]
    out = {"unplaced": investor_origin.unplaced_investors(recent, limit=100),
           "set": sorted(rows, key=lambda r: (r.get("source") != "article", r.get("name", "").lower())),
           "countries": {code: name for code, (name, _) in investor_origin.FOREIGN.items()}}
    return Response(json.dumps(out), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/investor-homes/set")
async def admin_set_investor_home(request: Request) -> dict:
    """Set, change or clear one investor's home country; country "none" marks it as belonging to no single country."""
    body = await _admin_body(request)
    from src.engines import investor_origin
    name = str(body.get("name") or "").strip()[:160]
    clear = bool(body.get("clear"))
    raw = str(body.get("country") or "").strip()
    country = None if raw.lower() == "none" else investor_origin.country_code(raw)
    if not name or (not clear and raw.lower() != "none" and not country):
        raise HTTPException(status_code=422, detail="Give the investor's name and a country from the list.")
    key = investor_origin.name_key(name)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_investor_home",
                       {"p_name_key": key, "p_name": name, "p_country": country or "", "p_clear": clear})
    if not r.is_success:
        log.error("admin_set_investor_home failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The country could not be saved.")
    await investor_homes(fresh=True)
    return {"name": name, "name_key": key, "country": None if clear else country, "cleared": clear}


@router.post("/api/admin/accounts/suspend")
async def admin_suspend_account(request: Request) -> Response:
    """Suspend or reinstate an account; needs DEAL_INTEL_ADMIN_KEY. Suspending ends its sessions, blocks sign-in, its
    API keys and alerts, and cancels a running Paystack renewal so a locked-out person is not charged again."""
    body = await _admin_body(request)
    email, suspend = str(body.get("email") or "").strip(), body.get("suspend")
    reason = str(body.get("reason") or "").strip()[:300]
    if not isinstance(suspend, bool):
        raise HTTPException(status_code=422, detail="Say whether to suspend or reinstate.")
    async with httpx.AsyncClient(timeout=20) as client:
        account = await _account_lookup(client, email)
        r = await _rpc(client, "admin_set_account_suspended", {"p_email": email, "p_suspend": suspend, "p_reason": reason})
        if not r.is_success:
            log.error("admin_set_account_suspended failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(status_code=502, detail="The account could not be updated.")
        renewal, warning = None, None
        if suspend:
            try:
                renewal = await _stop_paid_renewal(client, account)
            except HTTPException as e:       # the suspension stands; the owner is told to cancel in Paystack by hand
                warning = f"Suspended, but the Paystack renewal could not be cancelled ({e.detail}). Cancel it in Paystack."
    out = {"email": account["email"], "suspended": suspend, "renewal": renewal, "warning": warning}
    return Response(json.dumps(out), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/accounts/delete")
async def admin_delete_account(request: Request) -> Response:
    """Delete an account for good; needs DEAL_INTEL_ADMIN_KEY and the account's email typed again as confirmation.
    A running Paystack renewal is cancelled first, and nothing is deleted if that fails."""
    body = await _admin_body(request)
    email, confirm = str(body.get("email") or "").strip(), str(body.get("confirm") or "").strip()
    reason = str(body.get("reason") or "").strip()[:300]
    if confirm.lower() != email.lower():
        raise HTTPException(status_code=422, detail="Type the account's email exactly to confirm.")
    async with httpx.AsyncClient(timeout=20) as client:
        account = await _account_lookup(client, email)
        try:
            renewal = await _stop_paid_renewal(client, account)
        except HTTPException as e:
            raise HTTPException(status_code=502, detail=f"Nothing was deleted: the Paystack renewal could not be cancelled ({e.detail}).")
        r = await _rpc(client, "admin_delete_account", {"p_email": email, "p_confirm": confirm, "p_reason": reason})
        if not r.is_success:
            log.error("admin_delete_account failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(status_code=502, detail="The account could not be deleted.")
    out = {"email": account["email"], "result": r.json().get("result"), "renewal": renewal}
    return Response(json.dumps(out), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/accounts/log")
async def admin_moderation_log(request: Request) -> Response:
    """The last 50 suspensions, reinstatements and deletions (masked emails); needs DEAL_INTEL_ADMIN_KEY."""
    await _admin_body(request)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_moderation_log", {})
    if not r.is_success:
        raise HTTPException(status_code=502, detail="The log is unavailable.")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


# ── Owner settings: site switches, plans and prices, currencies, deal corrections ──

_SITE_DEFAULTS = {"announcement": {"on": False}, "signups": {"open": True}, "ai": {"on": True}}
_site_cache: dict = {}


async def site_settings(fresh: bool = False) -> dict:
    """The site switches (banner, sign-ups, AI briefs), cached for a minute; the defaults if the store is down."""
    hit = _site_cache.get("v")
    if hit and not fresh and time.monotonic() - hit[0] < 60:
        return hit[1]
    data = dict(_SITE_DEFAULTS)
    if _configured():
        try:
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.post(f"{SUPABASE_URL}/rest/v1/rpc/site_settings_public", headers=_headers(), json={})
            if r.status_code == 200 and isinstance(r.json(), dict):
                data = {**data, **r.json()}
        except httpx.HTTPError:
            pass
    _site_cache["v"] = (time.monotonic(), data)
    return data


@router.get("/api/site-settings")
async def public_site_settings() -> Response:
    """The banner and switches every page reads; nothing private."""
    data = await site_settings()
    return Response(json.dumps(data), media_type="application/json", headers={"Cache-Control": "public, max-age=60"})


def _settings_unavailable(r: httpx.Response, fn: str) -> HTTPException:
    log.error("%s failed: %s %s", fn, r.status_code, r.text[:300])
    if r.status_code == 404 or fn in r.text:
        return HTTPException(status_code=503, detail="Settings are not set up yet: run the site_settings migration.")
    return HTTPException(status_code=502, detail="Settings are unavailable.")


@router.post("/api/admin/settings")
async def admin_settings(request: Request) -> Response:
    """Switches, plans with prices and limits, and checkout currencies; needs DEAL_INTEL_ADMIN_KEY."""
    await _admin_body(request)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_settings", {})
    if not r.is_success:
        raise _settings_unavailable(r, "admin_settings")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


def _clean_text(value: object, limit: int) -> str:
    return " ".join(str(value or "").split())[:limit]


@router.post("/api/admin/settings/site")
async def admin_set_site(request: Request) -> dict:
    """Set one switch ("setting"): announcement {on, text, link, tone}, signups {open, message} or ai {on, message}."""
    body = await _admin_body(request)
    key, raw = body.get("setting"), body.get("value") if isinstance(body.get("value"), dict) else {}
    if key == "announcement":
        link = _clean_text(raw.get("link"), 300)
        if link and not (link.startswith("/") or link.startswith("https://")):
            raise HTTPException(status_code=422, detail="The link must start with / or https://.")
        value = {"on": raw.get("on") is True, "text": _clean_text(raw.get("text"), 240), "link": link or None,
                 "tone": raw.get("tone") if raw.get("tone") in ("info", "warning") else "info"}
        if value["on"] and not value["text"]:
            raise HTTPException(status_code=422, detail="Write the announcement before switching it on.")
    elif key == "signups":
        value = {"open": raw.get("open") is not False, "message": _clean_text(raw.get("message"), 240) or None}
    elif key == "ai":
        value = {"on": raw.get("on") is not False, "message": _clean_text(raw.get("message"), 240) or None}
    else:
        raise HTTPException(status_code=422, detail="Unknown setting.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_site_setting", {"p_key": key, "p_value": value})
    if not r.is_success:
        raise _settings_unavailable(r, "admin_set_site_setting")
    _site_cache.clear()
    return {"key": key, "value": value}


_PLAN_FIELDS = {"price_month_ngn": 100_000_000, "price_year_ngn": 1_000_000_000, "monthly_requests": 10_000_000,
                "ai_monthly": 100_000, "alerts_max": 10_000, "max_keys": 100, "seats": 1_000,
                "model_loads_monthly": 100_000}


@router.post("/api/admin/settings/plan")
async def admin_set_plan_terms(request: Request) -> Response:
    """Change one plan's prices (whole naira) or limits; people already subscribed keep their price."""
    body = await _admin_body(request)
    plan = str(body.get("plan") or "")
    raw = body.get("fields") if isinstance(body.get("fields"), dict) else {}
    if not re.fullmatch(r"[a-z_]{2,30}", plan):
        raise HTTPException(status_code=422, detail="Choose a plan.")
    fields: dict = {}
    for name, cap in _PLAN_FIELDS.items():
        value = raw.get(name)
        if value in (None, ""):
            continue
        if isinstance(value, bool) or not str(value).isdigit() or int(value) > cap:
            raise HTTPException(status_code=422, detail=f"{name.replace('_', ' ')} must be a whole number up to {cap:,}.")
        fields[name] = int(value)
    for flag in ("exports", "model_advanced"):
        if raw.get(flag) in (True, False):
            fields[flag] = raw[flag]
    if not fields:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_update_plan", {"p_plan": plan, "p_fields": fields})
    if not r.is_success:
        if "unknown_plan" in r.text:
            raise HTTPException(status_code=404, detail="No such plan.")
        raise _settings_unavailable(r, "admin_update_plan")
    try:
        from src import plans as _plans
        _plans._cache.clear()
    except Exception:                            # noqa: BLE001
        pass
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/settings/currencies")
async def admin_set_checkout_currencies(request: Request) -> dict:
    """Offer dollar checkout as well as naira, or naira only."""
    body = await _admin_body(request)
    if not isinstance(body.get("usd"), bool):
        raise HTTPException(status_code=422, detail="Say whether to accept dollars.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_currencies", {"p_usd": body["usd"]})
    if not r.is_success:
        raise _settings_unavailable(r, "admin_set_currencies")
    return {"currencies": r.json()}


@router.post("/api/admin/sources")
async def admin_sources(request: Request) -> Response:
    """Every news and private-capital source with whether it is read; needs DEAL_INTEL_ADMIN_KEY."""
    await _admin_body(request)
    from src.engines import source_switches
    source_switches._cache.clear()
    off = await run_in_threadpool(source_switches.disabled)
    rows = [{**src, "on": src["name"] not in off} for src in source_switches.all_sources()]
    return Response(json.dumps(rows), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/sources/set")
async def admin_set_source(request: Request) -> dict:
    """Switch one source on or off; the ingestion reads the change within five minutes."""
    body = await _admin_body(request)
    from src.engines import source_switches
    name, on = str(body.get("name") or ""), body.get("on")
    names = {s["name"] for s in source_switches.all_sources()}
    if name not in names or not isinstance(on, bool):
        raise HTTPException(status_code=422, detail="Choose a listed source and whether to read it.")
    source_switches._cache.clear()
    off = set(await run_in_threadpool(source_switches.disabled))
    (off.discard if on else off.add)(name)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_site_setting", {"p_key": "sources", "p_value": {"off": sorted(off & names)}})
    if not r.is_success:
        raise _settings_unavailable(r, "admin_set_site_setting")
    source_switches._cache.clear()
    return {"name": name, "on": on, "off": sorted(off & names)}


@router.post("/api/admin/country-alerts")
async def admin_country_alerts(request: Request) -> Response:
    """The country alerts that would go out today for every country (or the codes given), with the signals behind
    them: what a watchlist following that country receives on the next daily run. Needs DEAL_INTEL_ADMIN_KEY."""
    body = await _admin_body(request)
    codes = [c.upper() for c in (body.get("codes") or []) if isinstance(c, str) and re.fullmatch(r"[A-Za-z]{2}", c)]
    codes = codes or [c.iso2 for c in ac.COUNTRIES]
    signals = await _country_signals(codes)
    today = datetime.now(timezone.utc).date().isoformat()
    alerts = watch.country_signals({"countries": codes}, signals, today)
    upcoming = [{"country": code, "label": e["label"], "date": e["date"]}
                for code, sig in signals.items() for e in sig.get("elections") or []]
    out = {"date": today, "alerts": alerts, "countries_checked": len(signals),
           "policy_decisions": {k: v["policy"] for k, v in signals.items() if v.get("policy")},
           "fx_moves": {k: v["fx"] for k, v in signals.items() if v.get("fx")},
           "elections": sorted(upcoming, key=lambda e: e["date"])}
    return Response(json.dumps(out), media_type="application/json", headers={"Cache-Control": "no-store, private"})


_DEAL_STAGES = ("rumoured", "announced", "completed")


def _deal_summary(d: dict, others: list[dict] = ()) -> dict:
    from src.engines import deal_sanity
    return {**{k: d.get(k) for k in ("id", "announced", "deal_type", "stage", "target", "buyer", "seller", "amount_usd",
                                     "country", "headline", "excluded", "reviewed_on")},
            "quality_signals": deal_sanity.display_flags(d, others)}


_FIND_TYPES = ("acquisition", "merger", "equity_funding", "debt_financing", "fund_raise", "ipo", "exit", "joint_venture",
               "investment_opportunity")
_FIND_LIMIT = 50


@router.post("/api/admin/deals/find")
async def admin_find_deals(request: Request) -> Response:
    """Find deals by words or id, and narrow them by type, country and review state. Type 'review' in the text box
    to inspect the automated quality-review queue. At least a search of two characters or one filter is needed."""
    body = await _admin_body(request)
    q = _clean_text(body.get("q"), 120)
    deal_type = _clean_text(body.get("deal_type"), 30)
    country = _clean_text(body.get("country"), 20).upper()
    state = _clean_text(body.get("state"), 20)
    if deal_type and deal_type not in _FIND_TYPES:
        raise HTTPException(status_code=422, detail="Unknown deal type.")
    if country and not re.fullmatch(r"[A-Z]{2}", country):
        raise HTTPException(status_code=422, detail="Use a two-letter country code.")
    if state not in ("", "any", "reviewed", "unreviewed", "flagged"):
        raise HTTPException(status_code=422, detail="Unknown review state.")
    filtered = bool(deal_type or country or state not in ("", "any"))
    if len(q) < 2 and not filtered:
        raise HTTPException(status_code=422, detail="Type at least two characters, or a deal id, or pick a filter.")
    all_deals = await run_in_threadpool(deals)
    from src.engines import deal_sanity
    rows: list[dict] = []
    if re.fullmatch(r"[0-9a-f]{16}", q):
        one = await run_in_threadpool(_one_deal, q)
        rows = [one] if one else []
    elif q.casefold() in {"review", "needs review"}:
        # Evaluate every rule against the full deal set so duplicate-only records enter the queue.
        rows = [d for d in all_deals if deal_sanity.display_flags(d, all_deals)]
        rows.sort(key=lambda d: (len(deal_sanity.display_flags(d, all_deals)), d.get("announced") or ""), reverse=True)
    else:
        words = q.lower().split()
        for d in all_deals:
            text = f"{d.get('target') or ''} {d.get('headline') or ''} {d.get('buyer') or ''}".lower()
            if not d.get("merged_into") and all(w in text for w in words):
                rows.append(d)
        rows.sort(key=lambda d: d.get("announced") or "", reverse=True)
    if deal_type:
        rows = [d for d in rows if d.get("deal_type") == deal_type]
    if country:
        rows = [d for d in rows if d.get("country") == country or country in (d.get("countries") or [])]
    if state == "reviewed":
        rows = [d for d in rows if d.get("reviewed_on")]
    elif state == "unreviewed":
        rows = [d for d in rows if not d.get("reviewed_on")]
    elif state == "flagged":
        rows = [d for d in rows if deal_sanity.display_flags(d, all_deals)]
    return Response(json.dumps([_deal_summary(d, all_deals) for d in rows[:_FIND_LIMIT]]), media_type="application/json",
                    headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/deals/sector-queue")
async def admin_deal_sector_queue(request: Request) -> dict:
    """Live deals with no sector that no reviewed list or rule has placed, newest ids first by the order stored. A
    reviewer reads the headlines and adds the ones a headline settles to src/data/deal_sector_review.json; a new
    deal reaches this queue as soon as it is ingested without a sector."""
    await _admin_body(request)
    rows = await run_in_threadpool(deals)
    queue = [{"id": d.get("id"), "headline": d.get("headline"), "target": d.get("target"), "country": d.get("country")}
             for d in rows if not d.get("sector") and not d.get("sector_na") and d.get("deal_type") != "fund_raise"]
    return {"count": len(queue), "of": len(rows), "queue": queue[:200]}


@router.post("/api/admin/deals/review-rate")
async def admin_deal_review_rate(request: Request) -> dict:
    """What share of live deals carries an automated review signal, and how many only have data gaps (a missing
    country or sector). The share is the work that reaches a person; the aim is to keep it at 5% or below."""
    await _admin_body(request)
    from src.engines import deal_sanity
    return deal_sanity.review_rate(await run_in_threadpool(deals))


@router.post("/api/admin/forensics/analyze")
async def admin_forensics_analyze(request: Request) -> dict:
    """Check an uploaded PDF or image for tampering and AI-origin signals. The file arrives base64 encoded in the JSON
    body (`data_b64`, with its `filename` and an optional `claimed_date`), so no multipart library is needed. The
    report says which optional checks ran in this deployment. Nothing is stored."""
    body = await _admin_body(request)
    encoded = body.get("data_b64")
    if not isinstance(encoded, str) or not encoded:
        raise HTTPException(status_code=422, detail="Attach a PDF or an image.")
    if len(encoded) > document_forensics.UPLOAD_MAX_BYTES * 4 // 3 + 16:
        raise HTTPException(status_code=413, detail="The file is too large.")
    try:
        data = base64.b64decode(encoded, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(status_code=422, detail="The file could not be read.")
    claimed = body.get("claimed_date")
    if claimed not in (None, "") and not (isinstance(claimed, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", claimed)):
        raise HTTPException(status_code=422, detail="Give the publication date as YYYY-MM-DD.")
    return await run_in_threadpool(document_forensics.analyze_upload, data, _clean_text(body.get("filename"), 160) or "",
                                   claimed or None)


_FORENSIC_DECISIONS = ("alteration_likely", "explained_routine", "issuer_copy_requested", "unresolved")


def _decision_log_unavailable(r: httpx.Response, fn: str) -> HTTPException:
    log.error("%s failed: %s %s", fn, r.status_code, r.text[:300])
    if r.status_code == 404 or fn in r.text:
        return HTTPException(status_code=503, detail="The decision log is not set up yet: apply the forensic review migration.")
    return HTTPException(status_code=502, detail="The decision log is unavailable.")


@router.post("/api/admin/forensics/review")
async def admin_forensics_review(request: Request) -> dict:
    """Record a person's decision about a checked document. The log is append-only: a later decision about the same
    file is added beside the earlier one, never over it. Each entry keeps the flags the check raised at the time. A
    decision is a judgement; none of the outcomes marks a document verified."""
    body = await _admin_body(request)
    sha = str(body.get("sha256") or "").lower()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise HTTPException(status_code=422, detail="The file's hash is missing. Check the file again before deciding.")
    decision = body.get("decision")
    if decision not in _FORENSIC_DECISIONS:
        raise HTTPException(status_code=422, detail="Choose one of the four outcomes.")
    rationale = _clean_text(body.get("rationale"), 2000)
    if len(rationale) < 20:
        raise HTTPException(status_code=422, detail="Write at least 20 characters on why, so the reason can be read later.")
    flags = []
    for item in (body.get("flags") if isinstance(body.get("flags"), list) else [])[:60]:
        if isinstance(item, dict) and _clean_text(item.get("id"), 80):
            flags.append({"id": _clean_text(item.get("id"), 80), "severity": _clean_text(item.get("severity"), 12),
                          **({"strength": _clean_text(item.get("strength"), 12)} if item.get("strength") else {})})
    raw_caps = body.get("capabilities") if isinstance(body.get("capabilities"), dict) else {}
    engine = {"capabilities": {_clean_text(k, 40): v is True for k, v in list(raw_caps.items())[:12]}}
    url = _clean_text(body.get("url"), 2000)
    args = {"p_sha256": sha, "p_url": url if url.startswith(("https://", "http://")) else None,
            "p_filename": _clean_text(body.get("filename"), 160) or None, "p_decision": decision,
            "p_rationale": rationale, "p_flags": flags, "p_engine": engine}
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_forensic_review_add", args)
    if not r.is_success:
        raise _decision_log_unavailable(r, "admin_forensic_review_add")
    return r.json()


@router.post("/api/admin/forensics/reviews")
async def admin_forensics_reviews(request: Request) -> dict:
    """Decisions already recorded. With a file hash: that file's history, newest first. Without one: the latest
    decisions, how many files stand at each outcome, and how each flag has fared when a person has judged it."""
    body = await _admin_body(request)
    sha = str(body.get("sha256") or "").lower()
    if sha and not re.fullmatch(r"[0-9a-f]{64}", sha):
        raise HTTPException(status_code=422, detail="That is not a file hash.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_forensic_reviews", {"p_sha256": sha or None})
    if not r.is_success:
        raise _decision_log_unavailable(r, "admin_forensic_reviews")
    return r.json()


@router.post("/api/admin/deals/update")
async def admin_update_deal(request: Request) -> dict:
    """Correct a deal (target, buyer, seller, amount in dollars, type, stage, country) or hide it with a reason, or
    show it again. The record is marked reviewed, so the daily pipeline never undoes the owner's correction."""
    body = await _admin_body(request)
    deal_id = str(body.get("id") or "")
    if not re.fullmatch(r"[0-9a-f]{16}", deal_id):
        raise HTTPException(status_code=422, detail="Give the deal's id.")
    current = await run_in_threadpool(_one_deal, deal_id)
    if not current:
        raise HTTPException(status_code=404, detail="No such deal.")
    raw = body.get("set") if isinstance(body.get("set"), dict) else {}
    out = dict(current)
    for name in ("target", "buyer", "seller"):
        if name in raw:
            out[name] = _clean_text(raw[name], 160) or None
    if "amount_usd" in raw:
        value = raw["amount_usd"]
        if value in (None, ""):
            out["amount_usd"] = None
        elif isinstance(value, bool) or not re.fullmatch(r"\d{1,13}(\.\d{1,2})?", str(value)):
            raise HTTPException(status_code=422, detail="The amount must be a number of dollars.")
        else:
            out["amount_usd"] = float(value)
    if "deal_type" in raw:
        from src.engines.deals import DEAL_TYPES
        if raw["deal_type"] not in DEAL_TYPES:
            raise HTTPException(status_code=422, detail="Unknown deal type.")
        out["deal_type"] = raw["deal_type"]
    if "stage" in raw:
        if raw["stage"] not in _DEAL_STAGES:
            raise HTTPException(status_code=422, detail="The stage must be rumoured, announced or completed.")
        out["stage"] = raw["stage"]
    if "country" in raw:
        code = str(raw["country"] or "").upper()
        if not re.fullmatch(r"[A-Z]{2}", code):
            raise HTTPException(status_code=422, detail="The country must be a two-letter code.")
        out["country"] = code
        out["countries"] = [code] + [c for c in (current.get("countries") or []) if c != code]
    if body.get("hide"):
        out["excluded"] = "owner: " + (_clean_text(body.get("hide"), 200) or "hidden")
    elif body.get("unhide") is True:
        out.pop("excluded", None)
    if out == current:
        raise HTTPException(status_code=422, detail="Nothing to change.")
    out["reviewed_on"] = datetime.now(timezone.utc).date().isoformat()
    out["reviewed_by"] = "owner"
    async with httpx.AsyncClient(timeout=30) as client:
        r = await _rpc(client, "upsert_deals", {"p_rows": [out]})
    if r.status_code != 200:
        log.error("owner deal update failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The deal could not be saved.")
    _cache.clear()
    return _deal_summary(out)


_GRANT_LIMITS = {"monthly_requests": 10_000_000, "ai_monthly": 100_000, "alerts_max": 10_000,
                 "election_alerts_max": 1_000, "max_keys": 100}


@router.post("/api/admin/grants")
async def admin_grants(request: Request) -> Response:
    """Every account grant (extra or reduced limits over the plan), with its email; needs DEAL_INTEL_ADMIN_KEY."""
    await _admin_body(request)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_grants", {})
    if not r.is_success:
        log.error("admin_grants failed: %s %s", r.status_code, r.text[:300])
        missing = r.status_code == 404 or "admin_grants" in r.text
        raise HTTPException(status_code=503 if missing else 502,
                            detail="Grants are not set up yet: run the account_grants migration." if missing
                            else "Grants are unavailable.")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/grants/set")
async def admin_set_grant(request: Request) -> dict:
    """Give one account its own limits over its plan, or clear them; needs DEAL_INTEL_ADMIN_KEY. A limit left empty
    follows the plan; expires_at (YYYY-MM-DD) ends the grant at the start of that day, UTC."""
    body = await _admin_body(request)
    email = str(body.get("email") or "").strip().lower()
    if not _EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=422, detail="Give the account's email address.")
    clear = body.get("clear") is True
    grant: dict = {}
    if not clear:
        raw = body.get("grant") if isinstance(body.get("grant"), dict) else {}
        for field, cap in _GRANT_LIMITS.items():
            value = raw.get(field)
            if value in (None, ""):
                continue
            if isinstance(value, bool) or not isinstance(value, (int, str)) or not str(value).isdigit() or int(value) > cap:
                raise HTTPException(status_code=422, detail=f"{field.replace('_', ' ')} must be a whole number up to {cap:,}.")
            grant[field] = int(value)
        if raw.get("exports") in (True, False):
            grant["exports"] = raw["exports"]
        scopes = raw.get("api_scopes")
        if scopes is not None:
            from src.public_api import API_SCOPES
            if not isinstance(scopes, list) or not all(isinstance(x, str) and x in API_SCOPES for x in scopes) or not scopes:
                raise HTTPException(status_code=422, detail="Tick at least one API area, from the listed ones.")
            if set(scopes) != set(API_SCOPES):         # every area ticked is the same as no limit
                grant["api_scopes"] = sorted(set(scopes))
        if not grant:
            raise HTTPException(status_code=422, detail="Set at least one limit, or clear the grant.")
    expires = str(body.get("expires_at") or "").strip()
    if expires and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", expires):
        raise HTTPException(status_code=422, detail="The end date must be YYYY-MM-DD.")
    note = str(body.get("note") or "").strip()[:300]
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_grant", {"p_email": email, "p_grant": grant,
                                                  "p_expires_at": f"{expires}T00:00:00Z" if expires else None,
                                                  "p_note": note, "p_clear": clear})
    if not r.is_success:
        if "unknown_account" in r.text:
            raise HTTPException(status_code=404, detail="No account with that email.")
        log.error("admin_set_grant failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The grant could not be saved.")
    try:
        from src import plans as _plans
        _plans._cache.clear()                    # the new limits apply on the next request, not after the cache ages
    except Exception:                            # noqa: BLE001
        pass
    return {"email": email, "cleared": clear, "grant": grant, "expires_at": expires or None}


SITE_URL = (os.environ.get("NEXT_PUBLIC_SITE_URL") or os.environ.get("SITE_URL") or "https://deal-intelligence.app").strip().rstrip("/")


@router.post("/api/admin/auth-trouble")
async def admin_auth_trouble(request: Request) -> Response:
    """Failed sign-ups, sign-ins and password resets of the last two weeks, grouped by address, so the owner can
    see who is stuck; needs DEAL_INTEL_ADMIN_KEY. Addresses are never cached."""
    body = await _admin_body(request)
    try:
        days = max(1, min(int(body.get("days", 14) or 14), 30))
    except (TypeError, ValueError):
        days = 14
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_auth_trouble", {"p_days": days})
    if not r.is_success:
        log.error("admin_auth_trouble failed: %s %s", r.status_code, r.text[:300])
        missing = r.status_code == 404 or "admin_auth_trouble" in r.text
        raise HTTPException(status_code=503 if missing else 502,
                            detail="Sign-in trouble is not set up yet: run the auth_trouble migration." if missing
                            else "Sign-in trouble is unavailable.")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/accounts/help")
async def admin_account_help(request: Request) -> dict:
    """Help someone who is stuck; needs DEAL_INTEL_ADMIN_KEY. "reset" sends them a password-reset link, "confirm"
    sends the confirmation email again. Both go out through the site's own email sender, as if they had asked."""
    body = await _admin_body(request)
    email, kind = str(body.get("email") or "").strip().lower(), body.get("action")
    if not _EMAIL_RE.fullmatch(email):
        raise HTTPException(status_code=422, detail="Give the person's email address.")
    if kind not in ("reset", "confirm"):
        raise HTTPException(status_code=422, detail="Choose reset or confirm.")
    headers = {"apikey": SUPABASE_KEY, "Content-Type": "application/json"}
    async with httpx.AsyncClient(timeout=20) as client:
        if kind == "reset":
            r = await client.post(f"{SUPABASE_URL}/auth/v1/recover", headers=headers, json={"email": email},
                                  params={"redirect_to": f"{SITE_URL}/auth/callback?next=password-reset"})
        else:
            r = await client.post(f"{SUPABASE_URL}/auth/v1/resend", headers=headers,
                                  json={"type": "signup", "email": email,
                                        "options": {"emailRedirectTo": f"{SITE_URL}/auth/callback"}})
    if r.status_code == 429:
        raise HTTPException(status_code=429, detail="Too many emails to this address just now. Try again in a few minutes.")
    if not r.is_success:
        log.error("admin account help (%s) failed: %s %s", kind, r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="The email could not be sent.")
    return {"email": email, "sent": "password-reset link" if kind == "reset" else "confirmation email"}


@router.post("/api/admin/accounts")
async def admin_accounts(request: Request) -> Response:
    """Who has an account and who uses the app, for the owner's page; needs DEAL_INTEL_ADMIN_KEY."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict) or not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    try:
        days = max(1, min(int(body.get("days", 30) or 30), 365))
    except (TypeError, ValueError):
        days = 30
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_account_stats", {"p_days": days})
    if not r.is_success:
        log.error("admin_account_stats failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="Account statistics unavailable")
    # Email addresses: never cached anywhere on the way.
    return Response(json.dumps(r.json()), media_type="application/json",
                    headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/claims")
async def admin_claims(request: Request) -> Response:
    """Company-submitted facts for the owner to review (email addresses included); needs DEAL_INTEL_ADMIN_KEY."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict) or not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    status = body.get("status") if body.get("status") in ("published", "pending", "removed") else None
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_company_claims", {"p_status": status})
    if not r.is_success:
        log.error("admin_company_claims failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="Submissions unavailable")
    return Response(json.dumps(r.json()), media_type="application/json", headers={"Cache-Control": "no-store, private"})


@router.post("/api/admin/claims/status")
async def admin_claim_status(request: Request) -> dict:
    """Publish, hold or remove one company submission; needs DEAL_INTEL_ADMIN_KEY."""
    try:
        body = await request.json()
    except ValueError:
        body = {}
    if not isinstance(body, dict) or not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    claim_id, status = str(body.get("id") or ""), body.get("status")
    if not re.fullmatch(r"[0-9a-f-]{36}", claim_id) or status not in ("published", "pending", "removed"):
        raise HTTPException(status_code=422, detail="Invalid request")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "admin_set_company_claim", {"p_id": claim_id, "p_status": status})
    if not r.is_success:
        raise HTTPException(status_code=404 if "claim_not_found" in r.text else 502, detail="Could not update")
    return {"id": claim_id, "status": status}


# ── Account emails (Supabase Send Email hook -> SendByte) ────────────────────

@router.post("/api/auth/send-email")
async def auth_send_email(request: Request) -> Response:
    """Supabase Auth hands every account email here (signed, Standard Webhooks); it is written in the product's
    design and sent through SendByte. Supabase treats an empty 200 as sent and shows the error otherwise."""
    from src.engines import auth_emails

    def error(status: int, message: str) -> Response:
        return Response(json.dumps({"error": {"http_code": status, "message": message}}), status_code=status,
                        media_type="application/json", headers={"Cache-Control": "no-store"})

    body = (await request.body())[:200_000]
    headers = {k.lower(): v for k, v in request.headers.items()}
    try:
        auth_emails.verify_signature(body, headers, auth_emails.hook_secrets())
    except auth_emails.SignatureError as exc:
        log.warning("send-email hook rejected: %s", exc)
        return error(401, "Invalid signature.")
    try:
        payload = json.loads(body)
    except ValueError:
        return error(400, "Invalid payload.")
    messages = auth_emails.messages(payload if isinstance(payload, dict) else {})
    if not messages:
        return Response("{}", media_type="application/json")
    if not email_alerts.api_key():
        log.error("send-email hook: SENDBYTE_API_KEY is not set")
        return error(500, "Email delivery is not configured. Please try again later.")
    async with httpx.AsyncClient() as client:
        for m in messages:
            result = await email_alerts.send(
                client, m["to"], m["subject"], m["html"], m["text"], None,
                auth_emails.idempotency_key(headers.get("webhook-id", ""), m["to"], m["role"]),
                from_address=auth_emails.sender(), tags=["account", m["kind"]])
            if not result["sent"]:
                log.error("account email %s not sent: %s", m["kind"], result["error"])
                return error(502, "The email could not be sent. Please try again in a moment.")
    return Response("{}", media_type="application/json", headers={"Cache-Control": "no-store"})


@router.get("/api/auth/send-email")
async def auth_send_email_status() -> Response:
    """Whether account emails can be sent: the hook secret and the SendByte key are both set (never their values)."""
    from src.engines import auth_emails
    status = {"hook_secret": bool(auth_emails.hook_secrets()), "sendbyte": bool(email_alerts.api_key())}
    return Response(json.dumps({**status, "ready": all(status.values()), "sender": auth_emails.sender()}),
                    media_type="application/json",
                    headers={"Cache-Control": "no-store"})


# ── Independent review labelling ─────────────────────────────────────────────

def _review_token_hash(token: str) -> str:
    import hashlib
    return hashlib.sha256(token.encode()).hexdigest()


def _admin_key_ok(body: dict) -> bool:
    import hmac
    return bool(ADMIN_KEY and _configured() and hmac.compare_digest(str(body.get("key", "")), ADMIN_KEY))


def _review_sample(year: int) -> tuple[list[dict], list[dict]]:
    folder = _REVIEW / str(year)
    read = lambda name: [json.loads(line) for line in (folder / name).read_text().splitlines() if line.strip()]  # noqa: E731
    try:
        return read("items.jsonl"), read("pairs.jsonl")
    except OSError:
        raise HTTPException(status_code=404, detail="No review sample for that year.")


async def _review_body(request: Request) -> dict:
    try:
        body = json.loads((await request.body())[:20000] or b"{}")
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid request body.")
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Invalid request body.")
    return body


@router.post("/api/admin/review/annotators")
async def review_create_link(request: Request) -> dict:
    """Create a private labelling link for annotator A, annotator B or the adjudicator (owner only)."""
    import secrets
    body = await _review_body(request)
    if not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    role, name = str(body.get("role", "")), " ".join(str(body.get("name", "")).split())[:80]
    year = int(body.get("year") or (_review_years() or [0])[0])
    if role not in ("a", "b", "adjudicator") or not name or year not in _review_years():
        raise HTTPException(status_code=422, detail="Choose a role, a name and a year with a drawn sample.")
    token = secrets.token_urlsafe(24)
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "review_create_annotator", {"p_token_hash": _review_token_hash(token), "p_year": year,
                                                          "p_role": role, "p_name": name})
    if not r.is_success:
        raise HTTPException(status_code=502, detail="The link could not be created.")
    return {"token": token, "year": year, "role": role, "name": name, "path": f"/review?t={token}"}


@router.post("/api/review/session")
async def review_session(request: Request) -> dict:
    """What a labelling link may see: the blind sample, the guide and the holder's own labels.
    The adjudicator also receives both annotators' labels. Never the system's decisions."""
    body = await _review_body(request)
    token = str(body.get("token", ""))
    if not (_configured() and 20 <= len(token) <= 64):
        raise HTTPException(status_code=401, detail="This labelling link is not valid.")
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "review_session", {"p_token_hash": _review_token_hash(token)})
    session = r.json() if r.is_success else None
    if not session:
        raise HTTPException(status_code=401, detail="This labelling link is not valid or has been withdrawn.")
    items, pairs = _review_sample(session["year"])
    manifest = _read_json(_REVIEW / str(session["year"]) / "manifest.json") or {}
    return {**session, "items": items, "pairs": pairs, "guidelines_md": manifest.get("guidelines_md")}


@router.post("/api/review/label")
async def review_save(request: Request) -> dict:
    from src.engines import review_labels
    body = await _review_body(request)
    token, kind, item_id = str(body.get("token", "")), str(body.get("kind", "")), str(body.get("item_id", ""))
    pattern = review_labels.ITEM_ID if kind == "item" else review_labels.PAIR_ID if kind == "pair" else None
    if not (_configured() and 20 <= len(token) <= 64 and pattern and pattern.fullmatch(item_id)):
        raise HTTPException(status_code=422, detail="Invalid label request.")
    try:
        label = (review_labels.clean_item if kind == "item" else review_labels.clean_pair)(body.get("label") or {})
    except review_labels.LabelError as exc:
        raise HTTPException(status_code=422, detail=str(exc))
    async with httpx.AsyncClient(timeout=15) as client:
        r = await _rpc(client, "review_save_label", {"p_token_hash": _review_token_hash(token), "p_kind": kind,
                                                    "p_item_id": item_id, "p_label": label})
    if not r.is_success:
        raise HTTPException(status_code=502, detail="The label could not be saved; try again.")
    if r.json() is not True:
        raise HTTPException(status_code=401, detail="This labelling link is not valid or has been withdrawn.")
    return {"saved": True, "label": label}


def _review_export_files(year: int) -> dict[str, str]:
    from src.engines import review_labels
    items, pairs = _review_sample(year)
    r = _rpc_sync("review_export", {"p_year": year}, timeout=30)
    if not r.is_success:
        raise HTTPException(status_code=502, detail="Labels unavailable.")
    files = review_labels.to_files(r.json() or [], [i["item_id"] for i in items], [p["item_id"] for p in pairs])
    return {name: "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows) for name, rows in files.items()}


@router.post("/api/admin/review/export")
async def review_export_admin(request: Request) -> dict:
    body = await _review_body(request)
    if not _admin_key_ok(body):
        raise HTTPException(status_code=401, detail="Wrong key")
    year = int(body.get("year") or (_review_years() or [0])[0])
    return {"year": year, "files": await run_in_threadpool(_review_export_files, year)}


@router.get("/api/cron/review-export")
async def review_export_cron(request: Request, year: Optional[int] = Query(None, ge=2020, le=2100)) -> dict:
    """The scheduled import workflow pulls the labels here and commits them next to the sample."""
    if not _authorized_cron(request):
        raise HTTPException(status_code=401, detail="Scheduled workflow authorization required.")
    year = year or (_review_years() or [0])[0]
    return {"year": year, "files": await run_in_threadpool(_review_export_files, year)}


@router.get("/api/pulse")
async def market_pulse() -> dict:
    from src.engines import pulse
    if _configured():
        async with httpx.AsyncClient(timeout=15) as client:
            await refresh_live(client)
    rows_d, rows_e = await run_in_threadpool(deals), await run_in_threadpool(events)
    summary = _measured_summary()
    try:
        backtest = json.loads(_BACKTEST_SUMMARY.read_text())
        summary["alpha_validation"] = backtest.get("alpha_validation")
    except (OSError, ValueError):
        pass
    out = pulse.build(rows_d, rows_e, summary, today=datetime.now(timezone.utc).date())
    for card in out["events"]["latest"]:
        card["measured"] = event_measures(card.get("signal_type"))
    return out


# ── Evaluation ────────────────────────────────────────────────────────────────

_ROOT = Path(__file__).resolve().parents[1]
_DOWNLOADS = {
    "backtest_predictions.csv": ("docs/backtest_predictions.csv", "text/csv"),
    "deal_extraction_items.jsonl": ("evaluation/deals/extraction_items.jsonl", "application/x-ndjson"),
    "deal_extraction_labels.jsonl": ("evaluation/deals/extraction_labels.jsonl", "application/x-ndjson"),
    "deal_heldout_items.jsonl": ("evaluation/deals/heldout_extraction_items.jsonl", "application/x-ndjson"),
    "deal_heldout_labels.jsonl": ("evaluation/deals/heldout_extraction_labels.jsonl", "application/x-ndjson"),
    "dedup_items.jsonl": ("evaluation/deals/dedup_items.jsonl", "application/x-ndjson"),
    "dedup_labels.jsonl": ("evaluation/deals/dedup_labels.jsonl", "application/x-ndjson"),
    "identity_items.jsonl": ("evaluation/deals/identity_items.jsonl", "application/x-ndjson"),
    "identity_labels.jsonl": ("evaluation/deals/identity_labels.jsonl", "application/x-ndjson"),
    "names_heldout_items.jsonl": ("evaluation/deals/heldout_names_items.jsonl", "application/x-ndjson"),
    "names_heldout_labels.jsonl": ("evaluation/deals/heldout_names_labels.jsonl", "application/x-ndjson"),
    "deal_errors.jsonl": ("evaluation/deals/errors.jsonl", "application/x-ndjson"),
    "attribution_natural_items.jsonl": ("evaluation/attribution/natural_items.jsonl", "application/x-ndjson"),
    "attribution_natural_labels.jsonl": ("evaluation/attribution/natural_labels.jsonl", "application/x-ndjson"),
    "attribution_hard_items.jsonl": ("evaluation/attribution/hard_items.jsonl", "application/x-ndjson"),
    "attribution_hard_labels.jsonl": ("evaluation/attribution/hard_labels.jsonl", "application/x-ndjson"),
    "attribution_errors.jsonl": ("evaluation/attribution/errors.jsonl", "application/x-ndjson"),
}
_REVIEW = _ROOT / "evaluation" / "review"
_REVIEW_FILES = {
    "items.jsonl": "items.jsonl", "pairs.jsonl": "pairs.jsonl",
    "labels_template.jsonl": "labels_a.jsonl", "pair_labels_template.jsonl": "pair_labels_a.jsonl",
}


def _review_years() -> list[int]:
    """Years with a drawn review sample, newest first; a new year appears once its folder is committed."""
    try:
        return sorted((int(p.name) for p in _REVIEW.iterdir() if p.name.isdigit() and (p / "manifest.json").exists()),
                      reverse=True)
    except OSError:
        return []


def _review_downloads() -> dict[str, tuple[str, str]]:
    out = {}
    for year in _review_years():
        for public, local in _REVIEW_FILES.items():
            out[f"review_{year}_{public}"] = (f"evaluation/review/{year}/{local}", "application/x-ndjson")
        out[f"review_{year}_guidelines.md"] = ("evaluation/review/GUIDELINES.md", "text/markdown")
    return out


def _filled(path: Path, key: str) -> int:
    """Rows an annotator has completed: signed and with the main judgement made."""
    try:
        rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    except (OSError, ValueError):
        return 0
    return sum(1 for r in rows if r.get("annotator") and r.get(key) is not None)


_review_progress_cache: dict[int, tuple[float, dict]] = {}


def _review_live_progress(year: int) -> dict:
    cached = _review_progress_cache.get(year)
    if cached and time.time() - cached[0] < 120:
        return cached[1]
    live: dict = {}
    if _configured():
        try:
            r = _rpc_sync("review_progress", {"p_year": year}, timeout=8)
            live = r.json() if r.is_success and isinstance(r.json(), dict) else {}
        except (httpx.HTTPError, ValueError):
            live = {}
    _review_progress_cache[year] = (time.time(), live)
    return live


def _review_status(year: int) -> Optional[dict]:
    """Progress of one year's independent review; scores are published only once it is complete."""
    folder = _REVIEW / str(year)
    manifest = _read_json(folder / "manifest.json")
    if not manifest:
        return None
    live = _review_live_progress(year)
    progress = {
        "labels_a": _filled(folder / "labels_a.jsonl", "is_transaction"),
        "labels_b": _filled(folder / "labels_b.jsonl", "is_transaction"),
        "pair_labels_a": _filled(folder / "pair_labels_a.jsonl", "same_transaction"),
        "pair_labels_b": _filled(folder / "pair_labels_b.jsonl", "same_transaction"),
        "adjudicated": _filled(folder / "adjudicated_labels.jsonl", "is_transaction"),
        "adjudicated_pairs": _filled(folder / "adjudicated_pair_labels.jsonl", "same_transaction"),
    }
    # Labels entered on the labelling page count as soon as they are saved, before the import commits them.
    for key, live_key in (("labels_a", "a:item"), ("labels_b", "b:item"), ("pair_labels_a", "a:pair"),
                          ("pair_labels_b", "b:pair")):
        progress[key] = max(progress[key], int(live.get(live_key) or 0))
    labelled = (progress["labels_a"] == progress["labels_b"] == manifest["items"]
                and progress["pair_labels_a"] == progress["pair_labels_b"] == manifest["pairs"])
    resolved = progress["adjudicated"] == manifest["items"] and progress["adjudicated_pairs"] == manifest["pairs"]
    status = ("complete" if labelled and resolved else
              "labelled, awaiting adjudication" if labelled else "awaiting independent labels")
    manifest = {k: v for k, v in manifest.items() if k != "guidelines_md"}
    results = {}
    for source in ("independent", "automated"):
        scored = _read_json(folder / f"results_{source}.json")
        if scored:
            errors = scored.get("errors") or []
            results[source] = {**{k: v for k, v in scored.items() if k != "errors"},
                               "error_count": len(errors), "errors_sample": errors[:25]}
    return {**manifest, "year": year, "progress": progress, "status": status, "results": results,
            "downloads": [f"review_{year}_{f}" for f in [*_REVIEW_FILES, "guidelines.md"]]}


def _independent_review() -> Optional[dict]:
    years = _review_years()
    if not years:
        return None
    return {"current": _review_status(years[0]), "previous": [_review_status(y) for y in years[1:]]}


def _read_json(path: Path) -> Optional[dict]:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return None


@router.get("/api/evaluation/files")
async def evaluation_files() -> dict:
    return {"files": [{"name": k, "url": f"/api/evaluation/files/{k}", "available": _download_body(k) is not None}
                      for k in _all_downloads()]}


def _all_downloads() -> dict[str, tuple[str, str]]:
    return {**_DOWNLOADS, **_review_downloads()}


def _download_body(name: str) -> Optional[str]:
    downloads = _all_downloads()
    if name not in downloads:
        return None
    try:
        return (_ROOT / downloads[name][0]).read_text()
    except OSError:
        year = re.fullmatch(r"review_(\d{4})_guidelines\.md", name)
        if year:                                         # the hosted runtime drops Markdown; the manifest carries it
            return (_read_json(_REVIEW / year.group(1) / "manifest.json") or {}).get("guidelines_md")
        return None


@router.get("/api/evaluation/files/{name}")
async def evaluation_file(name: str) -> Response:
    downloads = _all_downloads()
    if name not in downloads:
        raise HTTPException(404, "Unknown file.")
    media = downloads[name][1]
    body = _download_body(name)
    if body is None:
        raise HTTPException(404, "File not published.")
    return Response(body, media_type=media, headers={"Content-Disposition": f'attachment; filename="{name}"'})


def _return_forecast_status() -> Optional[dict]:
    from src.engines import return_forecast
    return return_forecast.current_status(_read_json(_ROOT / "docs" / "return_forecast_validation.json"))


@router.get("/api/return-forecast")
async def return_forecast_estimate(market: str = Query(..., pattern="^(us|africa)$"),
                                   signal_type: str = Query(..., max_length=40),
                                   severity: str = Query(..., pattern="^(low|medium|high|critical)$")) -> dict:
    """A 10-day market-adjusted return estimate for a flag, issued only while the validation gates pass today."""
    from src.engines import return_forecast
    return return_forecast.estimate(_read_json(_ROOT / "docs" / "return_forecast_validation.json"),
                                    market, signal_type, severity)


def signal_track_records() -> list[dict]:
    """Every signal type at every severity, graded against how often its event happens with no flag."""
    from src.engines import measured
    from src.schemas.models import Severity, SignalType
    return [measured.track_record(t.value, sev.value) for t in SignalType for sev in (Severity.LOW, Severity.MEDIUM, Severity.HIGH)]


@router.get("/api/evaluation")
async def evaluation() -> dict:
    try:
        backtest = json.loads(_BACKTEST_SUMMARY.read_text())
    except (OSError, ValueError):
        backtest = None
    live = None
    if _configured():
        async with httpx.AsyncClient(timeout=15) as client:
            live = await refresh_live(client)
    return {"historical_backtest": backtest, "live_outcomes": live, "measured_now": _measured_summary(),
            "signal_report": _read_json(_ROOT / "docs" / "evaluation_report.json"),
            "return_forecast_validation": _return_forecast_status(),
            "data_quality": _read_json(_ROOT / "evaluation" / "deals" / "results.json"),
            "data_quality_baseline": _read_json(_ROOT / "evaluation" / "deals" / "results_baseline.json"),
            "attribution": _read_json(_ROOT / "evaluation" / "attribution" / "results.json"),
            "attribution_before": _read_json(_ROOT / "evaluation" / "attribution" / "results_before_rule_changes.json"),
            "independent_review": _independent_review(),
            "track_records": signal_track_records(),
            "method": "Historical: walk-forward replay, 30-day lookback, 90-day horizon, confirmation strictly after "
                      "each as-of date. Live: every hosted brief's signals labelled daily against later filings, "
                      "credible news and abnormal price moves."}


# ── Scheduled rolling ingestion ──────────────────────────────────────────────

@router.get("/api/cron/content-drafts")
async def cron_content_drafts(request: Request, dry_run: bool = False) -> dict:
    """Email today's social post drafts to the platform owner's confirmed Deal Intelligence account email.

    Resolve the address from Supabase Auth at send time. The workflow carries only the owner's stable user ID,
    never a manually copied email address. One email per day: repeated runs reuse the day's idempotency key."""
    if not _authorized_cron(request):
        raise HTTPException(status_code=401, detail="Scheduled workflow authorization required.")
    from src.engines import content_drafts, markets
    try:
        market = markets.overview(await run_in_threadpool(_market_snapshot))
        market["exchange_country"] = {e.get("code") or e.get("exchange"): e.get("country")
                                      for e in market.get("exchanges") or []}
    except Exception as e:                       # a market outage never stops the deal drafts
        log.warning("content drafts: market overview unavailable: %s", e)
        market = None
    from src.engines import market_briefing
    today = datetime.now(timezone.utc).date()
    try:
        instruments_now = await markets_instruments()
    except Exception as e:                       # instruments are optional in the email
        log.warning("content drafts: instruments unavailable: %s", e)
        instruments_now = None
    briefing = market_briefing.build(market, instruments_now, events(), today)
    monitors: list = []
    try:                                         # editions published in the last 3 days; their absence never stops the email
        found = await run_in_threadpool(_rpc_sync, "latest_monitor_editions", {"p_days": 3}, 10)
        if found.is_success and isinstance(found.json(), list):
            monitors = found.json()
        elif not found.is_success:
            log.warning("content drafts: monitor editions unavailable (HTTP %s)", found.status_code)
    except (httpx.HTTPError, ValueError) as exc:
        log.warning("content drafts: monitor editions unavailable: %s", type(exc).__name__)
    result = content_drafts.build(deals(), today, market, briefing, monitors)
    if dry_run:
        return {**result, "sent": False, "reason": "dry run"}
    owner_id = os.environ.get("DEAL_INTEL_OWNER_USER_ID", "").strip()
    if not owner_id:
        log.error("content drafts: DEAL_INTEL_OWNER_USER_ID is not configured")
        return {**result, "sent": False, "reason": "owner account is not configured"}
    to = _owner_notify_override()
    if to is None:
        try:
            recipient = _rpc_sync("election_alert_recipient", {"p_owner": owner_id}, timeout=10)
            if not recipient.is_success:
                log.error("content drafts: owner email lookup failed (HTTP %s)", recipient.status_code)
                return {**result, "sent": False, "reason": "owner email lookup failed"}
            to = recipient.json()
        except (httpx.HTTPError, ValueError, TypeError) as exc:
            log.error("content drafts: owner email lookup failed: %s", type(exc).__name__)
            return {**result, "sent": False, "reason": "owner email lookup failed"}
    if not isinstance(to, str) or not to.strip():
        return {**result, "sent": False, "reason": "owner account email is not confirmed"}
    to = to.strip()
    subject, body, text = content_drafts.render_email(result)
    async with httpx.AsyncClient() as client:
        sent = await email_alerts.send(client, to, subject, body, text, None,
                                       email_alerts.idempotency_key(f"content-drafts-{result['date']}", "owner"),
                                       tags=["content-drafts"])
    if sent["error"] == "http_409":           # today's email was already delivered; a repeat run is not a failure
        sent = {"sent": True, "status": 409, "error": None, "already_sent": True}
    if not sent["sent"]:
        log.error("content drafts email failed: %s", sent["error"])
    return {"date": result["date"], "drafts": len(result["drafts"]), "deals_in_window": result["deals_in_window"],
            "held_back": len(result.get("held_back") or []),
            "sent": sent["sent"], "error": sent["error"], "already_sent": bool(sent.get("already_sent"))}


def _monitor_sig(purpose: str, result_id: str) -> str:
    import hashlib, hmac
    return hmac.new((API_SECRET or "").encode(), f"{purpose}-monitor:{result_id}".encode(), hashlib.sha256).hexdigest()


def _approval_sig(result_id: str) -> str:
    return _monitor_sig("approve", result_id)


def _preview_url(result_id: str) -> str:
    """The draft as Deal Intelligence's own edition page shows it; the signature lets the owner read it, not publish it."""
    app = os.environ.get("DEAL_INTEL_APP_URL", "https://deal-intelligence.app").rstrip("/")
    return f"{app}/shared/research/{result_id}?preview={_monitor_sig('preview', result_id)}"


def _approval_url(result_id: str) -> str:
    base = os.environ.get("DEAL_INTEL_API_PUBLIC_URL", "https://api.deal-intelligence.app").rstrip("/")
    return f"{base}/api/monitor-editions/{result_id}/approve?sig={_approval_sig(result_id)}"


def _sig_ok(result_id: str, sig: str) -> bool:
    import hmac
    return bool(API_SECRET) and hmac.compare_digest(_approval_sig(result_id), sig or "")


def _page(title: str, body: str, status: int = 200):
    from html import escape
    from fastapi.responses import HTMLResponse
    return HTMLResponse(f"<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
                        f"<meta name=robots content=noindex><title>{escape(title)}</title>"
                        f"<body style='font:16px/1.5 system-ui,sans-serif;max-width:640px;margin:2rem auto;padding:0 16px'>"
                        f"<h1 style='font-size:1.3rem'>{escape(title)}</h1>{body}</body>", status_code=status)


_NOTIFY_EMAIL = re.compile(r"^[^@\s<>\"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$")


def _owner_notify_override() -> Optional[str]:
    """Where the owner's own notification emails (daily post drafts, edition approvals) go when the owner wants a
    different mailbox than the sign-in account's: OWNER_NOTIFY_EMAIL. Anything that is not a plain address is ignored,
    so a typo falls back to the account's confirmed email."""
    v = os.environ.get("OWNER_NOTIFY_EMAIL", "").strip()
    return v if _NOTIFY_EMAIL.match(v) else None


async def _announce_monitor_drafts(built: list[dict]) -> dict:
    """Email the owner stored draft editions: each on our own preview page (sources included), with a publish button."""
    owner_id = os.environ.get("DEAL_INTEL_OWNER_USER_ID", "").strip()
    to = _owner_notify_override() if owner_id else None
    if owner_id and to is None:
        try:
            rec = await run_in_threadpool(_rpc_sync, "election_alert_recipient", {"p_owner": owner_id}, 10)
            to = rec.json() if rec.is_success else None
        except (httpx.HTTPError, ValueError):
            to = None
    if not isinstance(to, str) or not to.strip():
        return {"sent": False, "reason": "owner email unavailable; the drafts are stored but not announced"}
    from html import escape
    parts, texts = [], []
    for r in built:
        link, preview = _approval_url(r["result_id"]), _preview_url(r["result_id"])
        parts.append(f"<h2 style='font-size:1.1rem'>{escape(r['question'])}</h2>"
                     f"<p><a href='{escape(preview, quote=True)}' style='background:#0b3d6b;color:#fff;padding:10px 16px;border-radius:6px;"
                     f"text-decoration:none'>Preview on Deal Intelligence</a> "
                     f"<span style='font-size:13px;color:#6b7280'>The edition as it will look, every source linked.</span></p>"
                     f"<pre style='white-space:pre-wrap;font:14px/1.5 system-ui,sans-serif'>{escape(r['answer'])}</pre>"
                     f"<p><a href='{link}' style='background:#0b5;color:#fff;padding:10px 16px;border-radius:6px;"
                     f"text-decoration:none'>Review and publish</a></p><hr>")
        texts.append(f"{r['question']}\n\nPreview on Deal Intelligence: {preview}\n\n{r['answer']}\n\nReview and publish: {link}\n")
    subject = "Monitor edition drafts ready for approval: " + ", ".join(r["question"] for r in built)
    intro = ("<p>These editions were built automatically from the deal records and are hidden until you publish them. "
             "Open the preview to read each one on Deal Intelligence with its sources, then publish. "
             "Ignoring this email leaves them unpublished.</p>")
    async with httpx.AsyncClient() as client:
        sent = await email_alerts.send(client, to.strip(), subject, intro + "".join(parts),
                                       "Built automatically; hidden until you publish.\n\n" + "\n".join(texts), None,
                                       email_alerts.idempotency_key("monitor-editions-" + "-".join(r["result_id"][:8] for r in built), "owner"),
                                       tags=["monitor-editions"])
    if not sent["sent"]:
        log.error("monitor editions email failed: %s %s", sent.get("error"), sent.get("detail"))
    return {"sent": sent["sent"], "error": sent.get("error"), "detail": sent.get("detail")}


@router.get("/api/cron/monitor-editions")
async def cron_monitor_editions(request: Request, dry_run: bool = False, force: bool = False, announce: str = "") -> dict:
    """Build the fortnightly Deal Flow and Climate editions as hidden drafts and email the owner a preview with an
    approval link. A series is built only when its latest edition is 13 or more days old; nothing goes public until
    the owner approves it."""
    if not _authorized_cron(request):
        raise HTTPException(status_code=401, detail="Scheduled workflow authorization required.")
    from src.engines import edition_builder as eb
    if announce:                                  # email stored drafts again (by id) instead of building new ones
        stored = []
        for rid in [x.strip() for x in announce.split(",") if x.strip()][:4]:
            try:
                rid = str(uuid.UUID(rid))
            except ValueError:
                raise HTTPException(400, "announce takes draft ids")
            r = await run_in_threadpool(_rpc_sync, "get_monitor_draft", {"p_id": rid}, 15)
            draft = r.json() if r.is_success else None
            if draft and draft.get("draft_state") == "draft":
                stored.append(draft)
        return {"announced": [d["result_id"] for d in stored], **(await _announce_monitor_drafts(stored) if stored else {"sent": False})}
    today = datetime.now(timezone.utc).date()
    state_r = await run_in_threadpool(_rpc_sync, "monitor_edition_state", {}, 15)
    if not state_r.is_success or not isinstance(state_r.json(), dict):
        raise HTTPException(502, "Could not read the monitor edition state.")
    state = state_r.json()
    all_deals = await run_in_threadpool(deals)
    built, skipped = [], {}
    for key, spec in eb.SERIES.items():
        st = state.get(spec["question"])
        if not force and not eb.due(st, today):
            skipped[key] = "latest edition built less than 13 days ago"
            continue
        result = eb.build(key, all_deals, today, int((st or {}).get("editions") or 0) + 1)
        if result is None:
            skipped[key] = f"fewer than {eb.MIN_ITEMS} qualifying deals in the last {eb.WINDOW_DAYS} days"
            continue
        problems = eb.check(result)
        if problems:
            skipped[key] = "failed checks: " + "; ".join(problems[:3])
            continue
        built.append(result)
    if dry_run:
        return {"dry_run": True, "skipped": skipped,
                "built": [{"question": r["question"], "items": len(r["deal_ids"]), "answer": r["answer"]} for r in built]}
    for r in built:
        saved = await run_in_threadpool(_rpc_sync, "save_monitor_draft", {"p_id": r["result_id"], "p_result": r}, 30)
        if not saved.is_success:
            log.error("monitor draft save failed: %s %s", saved.status_code, saved.text[:300])
            raise HTTPException(502, "Could not store a monitor draft.")
    out = {"built": [{"id": r["result_id"], "question": r["question"], "items": len(r["deal_ids"])} for r in built],
           "skipped": skipped, "sent": False}
    if not built:
        return out
    return {**out, **(await _announce_monitor_drafts(built))}


@router.get("/api/monitor-editions/{result_id}/preview")
async def monitor_edition_preview(result_id: str, sig: str = "") -> dict:
    import hmac
    try:
        rid = str(uuid.UUID(result_id))
    except ValueError:
        raise HTTPException(404, "Not found")
    if not API_SECRET or not hmac.compare_digest(_monitor_sig("preview", rid), sig or ""):
        raise HTTPException(404, "Not found")
    r = await run_in_threadpool(_rpc_sync, "get_monitor_draft", {"p_id": rid}, 15)
    draft = r.json() if r.is_success else None
    if not draft:
        raise HTTPException(404, "Not found")
    from src.engines import shared_research
    return shared_research.public_view(draft)


@router.get("/api/monitor-editions/{result_id}/approve")
async def monitor_edition_approve_page(result_id: str, sig: str = ""):
    """A confirmation page, not an action: link scanners that open the email's link must not publish anything."""
    from html import escape
    try:
        rid = str(uuid.UUID(result_id))
    except ValueError:
        return _page("Not found", "<p>This link is not valid.</p>", 404)
    if not _sig_ok(rid, sig):
        return _page("Not found", "<p>This link is not valid.</p>", 404)
    r = await run_in_threadpool(_rpc_sync, "get_monitor_draft", {"p_id": rid}, 15)
    draft = r.json() if r.is_success else None
    if not draft:
        return _page("Not found", "<p>This edition no longer exists.</p>", 404)
    app = os.environ.get("DEAL_INTEL_APP_URL", "https://deal-intelligence.app").rstrip("/")
    if draft.get("draft_state") == "published":
        return _page("Already published", f"<p><a href='{app}/shared/research/{rid}'>Open the published edition</a></p>")
    return _page("Publish this edition?", f"<p><b>{escape(str(draft.get('question')))}</b>, "
                 f"{escape(str(draft.get('publication_version')))}. {len(draft.get('evidence') or [])} sources.</p>"
                 f"<p>It becomes public at once, with no expiry.</p>"
                 f"<form method=post action='?sig={escape(sig)}'><button style='font-size:1rem;padding:10px 18px'>Publish</button></form>")


@router.post("/api/monitor-editions/{result_id}/approve")
async def monitor_edition_approve(result_id: str, sig: str = ""):
    try:
        rid = str(uuid.UUID(result_id))
    except ValueError:
        return _page("Not found", "<p>This link is not valid.</p>", 404)
    if not _sig_ok(rid, sig):
        return _page("Not found", "<p>This link is not valid.</p>", 404)
    r = await run_in_threadpool(_rpc_sync, "approve_monitor_draft", {"p_id": rid}, 15)
    app = os.environ.get("DEAL_INTEL_APP_URL", "https://deal-intelligence.app").rstrip("/")
    if not r.is_success:
        log.error("monitor approve failed: %s %s", r.status_code, r.text[:300])
        return _page("Could not publish", "<p>Try again in a minute.</p>", 502)
    if not r.json():
        return _page("Nothing to publish", f"<p>It was already published or no longer exists. <a href='{app}/shared/research/{rid}'>Open it</a></p>")
    return _page("Published", f"<p><a href='{app}/shared/research/{rid}'>Open the public edition</a></p>")


@router.get("/api/cron/country-snapshot")
async def cron_country_snapshot(request: Request) -> dict:
    """Capture an auditable risk-score snapshot for each of the 54 countries."""
    if not _authorized_cron(request):
        raise HTTPException(status_code=401, detail="Scheduled workflow authorization required.")
    captured_at = datetime.now(timezone.utc)
    data_as_of = country_risk.load_snapshot().get("retrieved")
    rows = []
    for c in ac.COUNTRIES:
        risk = country_risk.assess(c, fx=lambda _: None)
        rows.append({
            "iso2": c.iso2, "iso3": c.iso3, "country_name": c.name,
            "snapshot_date": captured_at.date().isoformat(), "score": risk["score"],
            "tier": risk["tier"], "coverage": risk["coverage"], "data_as_of": data_as_of,
            "captured_at": captured_at.isoformat(),
            "source": "World Bank WDI/WGI; source dataset date recorded separately",
            "source_url": f"https://api.worldbank.org/v2/country/{c.iso2.lower()}/indicator/FP.CPI.TOTL.ZG?format=json", "method": risk["method"],
            "components": risk["components"], "indicators": risk["indicators"],
            "snapshot_kind": "observed_at_capture",
        })
    if not _configured():
        raise HTTPException(status_code=503, detail="Country snapshot storage is not configured.")
    r = _rpc_sync("upsert_country_risk_snapshots", {"p_rows": rows}, timeout=45)
    if not r.is_success:
        log.error("country risk snapshot write failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(status_code=502, detail="Could not persist country risk snapshots.")
    return {"status": "ok", "captured_at": captured_at.isoformat(), "countries_submitted": len(rows),
            "rows_written": r.json(), "data_as_of": data_as_of,
            "note": "This captures the current score and inputs; it does not imply the underlying annual indicators were published on the capture date."}


def _needs_round_parties(d: dict) -> bool:
    """A visible equity round whose articles may name investors it does not yet carry. Either it names none and its
    articles have not been read (or were read without a result before other reports were searched, or by an older
    extractor), or it names only one or two and has not been read by this version of the extractor, since one
    article often names only the lead and another names the rest of the syndicate."""
    from src.engines import round_parties
    if d.get("deal_type") != "equity_funding" or not deals_mod.is_visible(d):
        return False
    named = len(investors.parties(d))
    checked = d.get("parties_checked") or {}
    current = (checked.get("v") or 1) >= round_parties.EXTRACTOR_VERSION
    if not named:
        return not checked or (checked.get("status") != "investors_found" and (not checked.get("searched") or not current))
    # A name run into the next clause by an earlier extractor ("Zedcrest Capital\u2014also") is read again too.
    cut = any("\u2014" in n for n in d.get("investors") or [] if isinstance(n, str))
    return (named < round_parties.THIN_ROUND_INVESTORS or cut) and not current


@router.get("/api/cron/enrich-rounds")
async def cron_enrich_rounds(request: Request, limit: int = Query(40, ge=1, le=80)) -> dict:
    """Read the articles of funding rounds that name no investor and record the investors they name, each
    with the sentence that names it. Every round tried is marked, so none is read twice."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    import asyncio
    from src.engines import round_parties
    _cache.clear()
    pending = sorted((d for d in await run_in_threadpool(_load, "deals") if _needs_round_parties(d)),
                     key=lambda d: d.get("announced") or "", reverse=True)
    batch = pending[:limit]
    deadline = time.monotonic() + 200
    sem = asyncio.Semaphore(4)

    def work(deal: dict) -> tuple[dict, str]:
        with httpx.Client(timeout=20, follow_redirects=True) as client:
            return round_parties.enrich(deal, client, read=round_parties.read_with_model)

    async def one(deal: dict) -> Optional[tuple[dict, str]]:
        async with sem:
            if time.monotonic() > deadline:
                return None                     # left for the next call
            try:
                return await asyncio.wait_for(run_in_threadpool(work, deal), timeout=80)
            except Exception as e:
                log.info("round enrichment failed for %s: %r", deal.get("id"), e)
                return None
    results = [r for r in await asyncio.gather(*(one(d) for d in batch)) if r]
    if results:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await _rpc(client, "upsert_deals", {"p_rows": [deal for deal, _ in results]})
        if r.status_code != 200:
            log.error("round enrichment write failed: status=%s body=%s", r.status_code, r.text[:300])
            raise HTTPException(502, "Round enrichment could not be saved; the run can be retried.")
        _cache.clear()
    statuses: dict[str, int] = {}
    for _, status in results:
        statuses[status] = statuses.get(status, 0) + 1
    return {"processed": len(results), "statuses": statuses, "remaining": len(pending) - len(results)}


_BOND_HEADLINE = re.compile(r"(?i)\b(?:bond|notes?|commercial\s+paper|sukuk|obligataire|\u00e9mission)\b")


def _needs_lenders(d: dict) -> bool:
    """A visible loan or facility that names no lender, whose reports have not been read for one by this version of
    the reader. A bond or commercial paper has no single lender, and a lender the headline names is already filled."""
    from src.engines import debt_parties
    if d.get("deal_type") != "debt_financing" or not deals_mod.is_visible(d) or d.get("reviewed_on"):
        return False
    seen = d.get("lenders_checked") or {}
    earlier = seen.get("status") == "lenders_found"           # lenders this reader recorded are read again by a newer version
    if ((d.get("buyer") or d.get("investors")) and not earlier) or _BOND_HEADLINE.search(d.get("headline") or ""):
        return False
    if not earlier and deals_mod.headline_lender(d):
        return False
    return (seen.get("v") or 0) < debt_parties.LENDER_VERSION or (
        seen.get("status") == "article_unreadable" and seen.get("on") != date.today().isoformat())


@router.get("/api/cron/enrich-lenders")
async def cron_enrich_lenders(request: Request, limit: int = Query(40, ge=1, le=80)) -> dict:
    """Read the reports of loans that name no lender and record the lender each names, with the sentence that names
    it. Patterns only (no model is called). Every record tried is marked, so none is read twice by a version."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    import asyncio
    from src.engines import debt_parties
    _cache.clear()
    pending = sorted((d for d in await run_in_threadpool(_load, "deals") if _needs_lenders(d)),
                     key=lambda d: d.get("announced") or "", reverse=True)
    batch = pending[:limit]
    deadline = time.monotonic() + 200
    sem = asyncio.Semaphore(4)

    def work(deal: dict) -> tuple[dict, str]:
        with httpx.Client(timeout=20, follow_redirects=True) as client:
            return debt_parties.enrich(deal, client)

    async def one(deal: dict) -> Optional[tuple[dict, str]]:
        async with sem:
            if time.monotonic() > deadline:
                return None
            try:
                return await asyncio.wait_for(run_in_threadpool(work, deal), timeout=80)
            except Exception as e:
                log.info("lender enrichment failed for %s: %r", deal.get("id"), e)
                return None
    results = [r for r in await asyncio.gather(*(one(d) for d in batch)) if r]
    if results:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await _rpc(client, "upsert_deals", {"p_rows": [deal for deal, _ in results]})
        if r.status_code != 200:
            log.error("lender enrichment write failed: status=%s body=%s", r.status_code, r.text[:300])
            raise HTTPException(502, "Lender enrichment could not be saved; the run can be retried.")
        _cache.clear()
    statuses: dict[str, int] = {}
    for _, status in results:
        statuses[status] = statuses.get(status, 0) + 1
    return {"processed": len(results), "statuses": statuses, "remaining": len(pending) - len(results)}


def _needs_confirmation(d: dict, names: Optional[re.Pattern]) -> bool:
    """A live equity or debt record whose article has not been checked by this version of the confirmation pass."""
    from src.engines import deal_confirm
    if d.get("deal_type") not in ("equity_funding", "debt_financing") or not deals_mod.is_visible(d) or d.get("reviewed_on"):
        return False
    seen = d.get("confirmation") or {}
    if seen.get("v", 0) >= deal_confirm.CONFIRM_VERSION and not (
            seen.get("status") == "unreadable" and seen.get("on") != date.today().isoformat()):
        return False                            # an unreadable page is tried again on a later day
    if seen.get("status") == "confirmed" and seen.get("v", 0) >= 3:
        return False                            # version 4 only reads currency conversions more kindly: never un-confirms
    return not names or bool(names.search(str(d.get("target") or "")))


@router.get("/api/cron/confirm-deals")
async def cron_confirm_deals(request: Request, limit: int = Query(30, ge=1, le=60),
                             names: Optional[str] = Query(default=None, max_length=400, pattern=r"^[\w ,.&'-]+$")) -> dict:
    """Read each record's article and record whether it confirms the stored amount, company and instrument. Only a
    `confirmation` block is written; types, amounts and targets are never changed here. `names` (comma separated)
    limits the pass to those companies; otherwise the largest and most recent records go first."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    import asyncio
    from src.engines import deal_confirm
    wanted = [n.strip() for n in (names or "").split(",") if n.strip()]
    pattern = re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in wanted) + r")(?!\w)", re.I) if wanted else None
    _cache.clear()
    pending = [d for d in await run_in_threadpool(_load, "deals") if _needs_confirmation(d, pattern)]
    pending.sort(key=lambda d: (float(d.get("amount_usd") or 0), d.get("announced") or ""), reverse=True)
    batch = pending[:limit]
    deadline = time.monotonic() + 200
    sem = asyncio.Semaphore(4)

    def work(deal: dict) -> dict:
        with httpx.Client(timeout=20, follow_redirects=True) as client:
            return deal_confirm.check_deal(deal, client)

    async def one(deal: dict) -> Optional[dict]:
        async with sem:
            if time.monotonic() > deadline:
                return None                     # left for the next call
            try:
                return await asyncio.wait_for(run_in_threadpool(work, deal), timeout=80)
            except Exception as e:
                log.info("deal confirmation failed for %s: %r", deal.get("id"), e)
                return None
    results = [r for r in await asyncio.gather(*(one(d) for d in batch)) if r]
    if results:
        async with httpx.AsyncClient(timeout=60) as client:
            r = await _rpc(client, "upsert_deals", {"p_rows": results})
        if r.status_code != 200:
            log.error("deal confirmation write failed: status=%s body=%s", r.status_code, r.text[:300])
            raise HTTPException(502, "Deal confirmations could not be saved; the run can be retried.")
        _cache.clear()
    statuses: dict[str, int] = {}
    for deal in results:
        status = deal["confirmation"]["status"]
        statuses[status] = statuses.get(status, 0) + 1
    return {"processed": len(results), "statuses": statuses, "remaining": len(pending) - len(results)}


# Exclusions reclassify() writes from the stored target alone, so that a later change to the rules can lift them.
_RULE_EXCLUSIONS = ("reclassified: the target names no company (", "reviewed: the target is not a company (")

_RESTORABLE_EXCLUSIONS = ("reclassified: the target is a development lender",
                          "reclassified: the target is a government, a state or a country",
                          "reclassified: no African country or market in the report:")


def _restore_wrongly_excluded(existing: dict[str, dict], out: dict[str, dict]) -> None:
    """Records an earlier rule excluded that the current rules keep: a lender named as the target was dropped as "not a
    borrowing company", which hid genuine loans whose borrower the extractor had missed, and "FG Gold" was read as the
    Federal Government. The exclusion is lifted, and
    only when the stored reason is one this rule wrote, the record was never reviewed, and no rule excludes it now."""
    for d in existing.values():
        reason = d.get("excluded")
        if reason == "reclassified: a sentence, not a named party" and not d.get("reviewed_on") and d["id"] not in out:
            # Only when the sentence was a clipped investor name ("Visa Makes" beside "Visa") that the rules now drop.
            change = deals_mod.reclassify({k: v for k, v in d.items() if k != "excluded"})
            if change and "excluded" not in change and "investors" in change:
                out[d["id"]] = {**{k: v for k, v in d.items() if k != "excluded"}, **change}
            continue
        if isinstance(reason, str) and reason.startswith(_RULE_EXCLUSIONS) and not d.get("reviewed_on") and d["id"] not in out:
            # An exclusion a rule wrote stands only while a rule still writes it: a size-only asset named after its buyer,
            # a licence list ("OMLs 86, 88"), a bond whose issuer the headline names, or a company the reviewed list wrongly
            # held as a phrase ("Pineapple") is kept once the current rules read the record differently.
            change = deals_mod.reclassify({k: v for k, v in d.items() if k != "excluded"})
            if not change or "excluded" not in change:
                out[d["id"]] = {**{k: v for k, v in d.items() if k != "excluded"}, **(change or {})}
            continue
        if isinstance(reason, str) and reason.startswith("historical quality gate:") and not d.get("reviewed_on") \
                and d["id"] not in out:
            # The backfill gate ran once, on the rules of the day (it held "Eaton" and "Nigerian-born Moove" for want of an
            # African signal the rules now read). The record is released when the same gate passes it today.
            parties = [d.get("target"), d.get("buyer"), *(d.get("investors") or [])]
            publishers = [s.get("publisher") for s in d.get("sources") or []]
            if not deals_mod.history_exclusion(d.get("headline") or "", parties, publishers) \
                    and not deals_mod.not_a_deal(d.get("headline") or "", d.get("target"), d.get("deal_type")):
                out[d["id"]] = {k: v for k, v in d.items() if k != "excluded"}
            continue
        if not isinstance(reason, str) or not reason.startswith(_RESTORABLE_EXCLUSIONS) or d.get("reviewed_on"):
            continue
        if d["id"] in out or deals_mod.not_a_deal(d.get("headline") or "", d.get("target"), d.get("deal_type")):
            continue
        if reason.startswith("reclassified: no African country or market in the report:") \
                and deals_mod.unplaced_foreign_exclusion({**d, "excluded": None}):
            continue
        out[d["id"]] = {k: v for k, v in d.items() if k != "excluded"}


def _reclassify_stored(existing: dict[str, dict], merged: dict[str, dict]) -> dict[str, dict]:
    """Stored records the current rules correct (deals.reclassify): a roundup or a non-company target is
    excluded, a bond or loan stored as an equity round gets its type, and a record whose new type matches another
    stored record of the same transaction is merged into it."""
    visible = [d for d in existing.values() if deals_mod.is_visible(d)]
    out: dict[str, dict] = {}
    # Companies the data already places in Africa: the subject of a deal whose reports name an African place.
    african_companies = {deals_mod.normalise_name(d.get("target")) for d in visible
                         if d.get("target") and deals_mod.african_text_link(d)}
    for d in visible:
        current = merged.get(d["id"], d)
        if current.get("reviewed_on"):
            # A reviewer's decision stands, except for the mechanical field corrections on fields the review never touched.
            fixes = deals_mod.reviewed_field_fixes(current)
            if fixes:
                out[d["id"]] = {**current, **fixes}
            continue
        if deals_mod.foreign_only(current):
            names = [current.get("target"), current.get("buyer"), current.get("seller"), *(current.get("investors") or [])]
            if not any(isinstance(n, str) and deals_mod.normalise_name(n) in african_companies for n in names):
                out[d["id"]] = {**current, "excluded": "reclassified: no African company, investor or market in the reports"}
                continue
        change = deals_mod.reclassify(current)
        if not change:
            continue
        fixed = {**current, **change}
        if "deal_type" in change:
            twin = next((o for o in visible if o["id"] != d["id"] and o["id"] not in out
                         and deals_mod.same_transaction(fixed, o)), None)
            if twin:
                fixed["merged_into"] = twin["id"]
                # The record that absorbs this one also gains its sources, so its count of reports stays true.
                have = out.get(twin["id"], twin)
                known = {s.get("url") for s in have.get("sources") or []}
                extra = [s for s in fixed.get("sources") or [] if s.get("url") not in known]
                if extra:
                    out[twin["id"]] = {**have, "sources": [*(have.get("sources") or []), *extra]}
        prior = out.get(d["id"])
        if prior and prior.get("sources") and not change.get("merged_into"):
            known = {s.get("url") for s in fixed.get("sources") or []}
            fixed["sources"] = [*(fixed.get("sources") or []), *[s for s in prior["sources"] if s.get("url") not in known]]
        out[d["id"]] = fixed
    # Theme tags (AI, data centres, connectivity, towers): a plain label, so it is applied to every live record the rules
    # have not already excluded or merged, and removed when the words no longer support it.
    for d in visible:
        base = out.get(d["id"], merged.get(d["id"], d))
        if base.get("reviewed_on") or base.get("excluded") or base.get("merged_into"):
            continue
        tags = deals_mod.themes(base)
        if tags != (base.get("themes") or []):
            labelled = {k: v for k, v in base.items() if k != "themes"}
            out[d["id"]] = {**labelled, "themes": tags} if tags else labelled
    _restore_wrongly_excluded(existing, out)
    # A record just released from an exclusion is live from now on, so it is compared with its twins in this same pass
    # (released "Nigerian-born Moove" beside the live "Moove"), not shown as a duplicate until the next one.
    shown = {d["id"] for d in visible}
    released = [existing[i] for i, r in out.items() if i in existing and i not in shown and not r.get("excluded")
                and not r.get("merged_into") and existing[i].get("excluded")]
    _merge_stored_duplicates([*visible, *released], out, existing)
    # A record folded into another keeps its own type; when the rules now read it differently, it follows, so a hidden
    # duplicate never carries a stale type ("Terra raises $18M, opens ... facility in Ghana" as debt).
    for d in existing.values():
        if d["id"] in out or not d.get("merged_into") or d.get("excluded") or d.get("reviewed_on"):
            continue
        change = deals_mod.reclassify(d)
        if change and "excluded" not in change and change.get("deal_type") not in (None, d.get("deal_type")):
            out[d["id"]] = {**d, "deal_type": change["deal_type"], **({"round": None} if "round" in change else {})}
    return out


_DESCRIPTIVE_TARGET_WORDS = {"label", "studio", "startup", "company", "firm", "business", "platform", "bank", "insurer",
                             "lender", "fintech", "hospital", "miner", "brewery", "operator", "group", "unit", "stake",
                             "subsidiary", "provider", "app", "network", "fund", "manager"}


_FUND_NAME = re.compile(r"(?i)\bfund(?:\s+(?:[IVX]+|\d+))?$")


def _fund_house_name(kept: Optional[str], other: Optional[str]) -> dict:
    """The manager's name for a merged fund close ("Ninety One" over "Africa Credit Opps Fund", "Climate Fund
    Managers" over "CFM"); the fund's own name is kept as fund_name."""
    names = [n for n in (kept, other) if n]
    managers = [n for n in names if not _FUND_NAME.search(n)]
    funds = [n for n in names if _FUND_NAME.search(n)]
    out: dict = {}
    if managers:
        # The kept name stands ("Aqua-Spark", not "Aqua-Spark Africa"), unless it only abbreviates the other
        # ("CFM" for "Climate Fund Managers").
        choice = kept if kept in managers else managers[0]
        for m in managers:
            if m != choice and deals_mod._acronym(m) == re.sub(r"[^A-Za-z]", "", choice).upper():
                choice = m
        out["target"] = choice
    if funds:
        out["fund_name"] = max(funds, key=len)
    return out


def _fold_republished(visible: list[dict], out: dict[str, dict]) -> None:
    """One article stored twice under two dates (a feed that re-dates a page): the same headline, target and buyer. The earliest report keeps the deal and the later one points at it. A reviewer's decision stands."""
    groups: dict[tuple, list[dict]] = {}
    for d in visible:
        current = out.get(d["id"], d)
        if current.get("merged_into") or current.get("excluded") or current.get("reviewed_on"):
            continue
        headline = deals_mod.normalise_name(current.get("headline"))
        if len(headline) < 25 or not current.get("announced"):
            continue
        key = (headline, deals_mod.normalise_name(current.get("target")),
               deals_mod.normalise_name(current.get("buyer")))
        groups.setdefault(key, []).append(current)
    for rows in groups.values():
        if len(rows) < 2 or len({r["announced"] for r in rows}) < 2:
            continue
        keep = min(rows, key=lambda r: (r["announced"], r["id"]))
        for r in rows:
            if r["id"] != keep["id"]:
                out[r["id"]] = {**r, "merged_into": keep["id"]}


def _days_apart(a: dict, b: dict) -> Optional[int]:
    try:
        return abs((date.fromisoformat(a["announced"][:10]) - date.fromisoformat(b["announced"][:10])).days)
    except (KeyError, TypeError, ValueError):
        return None


def _fold_parent_and_brand(visible: list[dict], out: dict[str, dict]) -> None:
    """One purchase reported under two names for its target (Yum! Brands buying a stake in Food Concepts, reported as
    "Chicken Republic" by other outlets; an asset and the company that owns it; a spelling). Two unreviewed
    acquisitions by one buyer in one country, within a week, that the reviewed parent_brands and target_aliases
    lists relate, are one deal: the fuller record keeps both reports' sources and the main name as its target, and
    a parent's brand is kept in also_targets."""
    rows = [out.get(d["id"], d) for d in visible]
    rows = [r for r in rows if not (r.get("merged_into") or r.get("excluded") or r.get("reviewed_on"))
            and r.get("deal_type") == "acquisition" and r.get("announced")]
    rows.sort(key=lambda r: (-len(r.get("sources") or []), r["id"]))
    absorbed: set[str] = set()
    for i, keep in enumerate(rows):
        if keep["id"] in absorbed:
            continue
        for other in rows[i + 1:]:
            if other["id"] in absorbed:
                continue
            gap = _days_apart(keep, other)
            rel = deals_mod.related_targets(keep.get("target"), other.get("target"))
            if gap is None or gap > 7 or not rel or keep.get("country") != other.get("country"):
                continue
            buyers = [deals_mod.restored_bang_buyer(r) or r.get("buyer") for r in (keep, other)]
            if not buyers[0] or deals_mod.normalise_name(buyers[0]) != deals_mod.normalise_name(buyers[1]):
                continue
            which, kind = rel
            main, side = (keep["target"], other["target"]) if which == "a" else (other["target"], keep["target"])
            known = {x.get("url") for x in keep.get("sources") or []}
            extra = [x for x in other.get("sources") or [] if x.get("url") not in known]
            merged = {**keep, "target": main, "buyer": buyers[0], "sources": [*(keep.get("sources") or []), *extra]}
            if kind == "brand":
                merged["also_targets"] = sorted({*(keep.get("also_targets") or []), side})
            out[keep["id"]] = merged
            out[other["id"]] = {**other, "merged_into": keep["id"]}
            absorbed.add(other["id"])
            keep = merged


def _figure_in_titles(amount: Optional[float], titles: list[str]) -> bool:
    """Whether a report's own headlines quote this amount ("$2.2 billion", "US$6.2bn", "$40 million")."""
    if not amount:
        return False
    unit, word = (1e9, r"(?:billion|bn|b)") if amount >= 1e9 else (1e6, r"(?:million|mln|mn|m)")
    figure = f"{amount / unit:g}".replace(".", r"\.")
    pattern = re.compile(rf"(?i)(?<![\d.]){figure}\s*{word}\b")
    return any(pattern.search(t or "") for t in titles)


def _fold_restated(visible: list[dict], out: dict[str, dict]) -> None:
    """One purchase reported with two figures (a stake's price and the target's whole value: MTN and IHS, "$2.2 billion"
    and "$6.2 billion"). Two unreviewed acquisitions by one buyer of one target within a year are one deal when a report
    stored on the fuller record quotes the other record's figure. The other record points at the fuller one. A sale
    reported from the seller's side within three days of the purchase (a government selling its stake) folds the same way."""
    rows = [out.get(d["id"], d) for d in visible]
    # A reviewed record is never folded into another, but an unreviewed duplicate is folded into it.
    rows = [r for r in rows if not (r.get("merged_into") or r.get("excluded"))
            and r.get("deal_type") in ("acquisition", "merger", "exit") and r.get("announced")]
    rows.sort(key=lambda r: (-len(r.get("sources") or []), r["id"]))
    absorbed: set[str] = set()
    for i, keep in enumerate(rows):
        if keep["id"] in absorbed:
            continue
        kt = deals_mod._name_tokens(keep.get("target")) - {"group", "holdings", "plc", "limited"}
        titles = [x.get("title") or "" for x in keep.get("sources") or []] + [keep.get("headline") or ""]
        for other in rows[i + 1:]:
            if other["id"] in absorbed or other["id"] == keep["id"] or other.get("reviewed_on"):
                continue
            gap = _days_apart(keep, other)
            ot = deals_mod._name_tokens(other.get("target")) - {"group", "holdings", "plc", "limited"}
            if gap is None or not kt & ot:
                continue
            restated = (keep.get("deal_type") in ("acquisition", "merger") and other.get("deal_type") in ("acquisition", "merger")
                        and gap <= 365 and keep.get("buyer") and deals_mod.normalise_name(keep.get("buyer")) == deals_mod.normalise_name(other.get("buyer"))
                        and other.get("amount_usd") and (
                            _figure_in_titles(other["amount_usd"], titles)
                            # The same price converted on two days ("N95.5 billion" as $62.57M and $62.90M).
                            or (gap <= 7 and keep.get("amount_usd")
                                and abs(keep["amount_usd"] - other["amount_usd"]) <= 0.02 * max(keep["amount_usd"], other["amount_usd"]))))
            seller_side = (gap <= 3 and {keep.get("deal_type"), other.get("deal_type")} == {"acquisition", "exit"}
                           and "stake" in ((keep.get("headline") or "") + " " + (other.get("headline") or "")).lower()
                           and other.get("deal_type") == "exit")
            if restated or seller_side:
                have = out.get(keep["id"], keep)
                known = {x.get("url") for x in have.get("sources") or []}
                extra = [x for x in other.get("sources") or [] if x.get("url") not in known]
                if extra and not have.get("reviewed_on"):
                    out[keep["id"]] = {**have, "sources": [*(have.get("sources") or []), *extra]}
                out[other["id"]] = {**other, "merged_into": keep["id"]}
                absorbed.add(other["id"])


def _merge_stored_duplicates(visible: list[dict], out: dict[str, dict], existing: dict[str, dict] | None = None) -> None:
    """Stored records that are two reports of one transaction (deals.strong_same_report): the fuller record
    keeps both reports' sources and the other points at it. A reviewer's decision stands: a reviewed record is
    never folded into another, though an unreviewed duplicate is folded into it."""
    from collections import defaultdict as _dd
    _fold_republished(visible, out)
    _fold_restated(visible, out)
    _fold_parent_and_brand(visible, out)
    # A loan already folded under its lender's name takes the borrower the folded report named.
    stored = existing or {}
    for folded in stored.values():
        into = folded.get("merged_into")
        if not into or folded.get("deal_type") != "debt_financing" or into not in stored:
            continue
        survivor = out.get(into, stored[into])
        if survivor.get("reviewed_on") or survivor.get("excluded") or survivor.get("merged_into"):
            continue
        st, ft = survivor.get("target"), folded.get("target")
        if isinstance(st, str) and isinstance(ft, str) and deals_mod._is_named_lender(st) \
                and not deals_mod._is_named_lender(ft):
            out[into] = {**survivor, "target": ft}
    buckets: dict[str, list[dict]] = _dd(list)
    for d in visible:
        current = out.get(d["id"], d)
        if current.get("merged_into") or current.get("excluded"):
            continue
        keys = set(deals_mod._name_tokens(current.get("target")))
        if current.get("deal_type") in ("acquisition", "merger") and not deals_mod._junk_party(current.get("buyer")):
            # One purchase reported under the business and under its owner shares no name word, only the buyer.
            keys.add(f"buy:{deals_mod.normalise_name(current.get('buyer'))}")
        if current.get("deal_type") == "fund_raise":
            # A fund close is reported under the manager, its abbreviation or the fund's name ("CFM", "Climate
            # Fund Managers", "SA-H2 Fund"): fund raises are also grouped by abbreviation and headline words.
            target = current.get("target") or ""
            keys |= {f"fr:{k}" for k in (deals_mod._acronym(target), re.sub(r"[^A-Za-z]", "", target).upper()) if len(k) >= 2}
            keys |= {f"frh:{t}" for t in deals_mod.normalise_name(current.get("headline")).split()
                     if len(t) >= 4 and t not in deals_mod._GENERIC_TARGET_WORDS}
        if current.get("amount_usd"):
            # Reports of one deal under different names ("ShafDB", "Shelter Afrique Development Bank") share
            # the figure; strong_same_report still decides.
            keys.add(f"usd:{round(current['amount_usd'])}")
        for token in keys:
            buckets[token].append(current)

    def fuller(x: dict) -> tuple:
        return (bool(x.get("amount_usd")), len(x.get("sources") or []), x.get("buyer") is not None,
                -(int((x.get("announced") or "9999")[:4]) if (x.get("announced") or "")[:4].isdigit() else 9999), x["id"])

    absorbed: set[str] = set()
    for group in buckets.values():
        if len(group) > 80:                             # a common word, not a company: never compared wholesale
            continue
        for i, a in enumerate(group):
            for b in group[i + 1:]:
                if a["id"] == b["id"] or a["id"] in absorbed or b["id"] in absorbed:
                    continue
                if a.get("reviewed_on") and b.get("reviewed_on"):
                    continue
                if not deals_mod.strong_same_report(a, b):
                    continue
                keep, drop = (a, b) if fuller(a) >= fuller(b) else (b, a)
                if drop.get("reviewed_on"):
                    keep, drop = drop, keep
                # One LP's commitment beside a fund's close: the close (the larger figure) is the deal.
                if a.get("deal_type") == b.get("deal_type") == "fund_raise" and a.get("amount_usd") and b.get("amount_usd"):
                    keep, drop = (a, b) if a["amount_usd"] >= b["amount_usd"] else (b, a)
                # A vehicle close and a later equity report of it: the fund close is the deal, the equity report its echo.
                if {a.get("deal_type"), b.get("deal_type")} == {"fund_raise", "equity_funding"}:
                    keep, drop = (a, b) if a.get("deal_type") == "fund_raise" else (b, a)
                if drop.get("reviewed_on"):
                    continue
                merged = deals_mod.merge(out.get(keep["id"], keep), out.get(drop["id"], drop))
                merged["id"] = keep["id"]
                if keep.get("reviewed_on"):
                    # The reviewer's record keeps every field they checked; it only gains the other report's sources.
                    reviewed = out.get(keep["id"], keep)
                    merged = {**reviewed, "sources": merged.get("sources") or reviewed.get("sources")}
                    out[keep["id"]] = merged
                    out[drop["id"]] = {**out.get(drop["id"], drop), "merged_into": keep["id"]}
                    absorbed.add(drop["id"])
                    continue
                # A kept target that is only a description ("Kenyan Label") takes the other report's real name
                # ("Kenyan Label AI Records"); a real name is never swapped for a longer description.
                kt, dt = deals_mod._name_tokens(merged.get("target")), deals_mod._name_tokens(drop.get("target"))
                if dt > kt and not (kt - _DESCRIPTIVE_TARGET_WORDS - investors._DEMONYMS):
                    merged["target"] = drop.get("target")
                elif deals_mod.abbreviates(merged.get("target"), drop.get("target")):
                    merged["target"] = drop.get("target")        # the full name over its abbreviation
                elif deals_mod.is_beneficiary(merged.get("target")) and not deals_mod.is_beneficiary(drop.get("target")):
                    merged["target"] = drop.get("target")        # the borrower over who the facility is for
                if keep.get("deal_type") == drop.get("deal_type") == "fund_raise":
                    merged.update(_fund_house_name(merged.get("target"), drop.get("target")))
                # A loan stored once under its borrower and once under the party that reported it as the lender or the
                # arranger ("Africa Go Green Fund" for Greenwheels Africa's debt): the borrower is the one the other
                # record names as its buyer, unless that party is itself a named lender.
                if keep.get("deal_type") == drop.get("deal_type") == "debt_financing":
                    dt, kb = drop.get("target"), keep.get("buyer")
                    if dt and kb and not deals_mod._is_named_lender(dt) and deals_mod._party_match(kb, dt) \
                            and not deals_mod._party_match(kb, keep.get("target")):
                        merged["target"] = dt
                    # One report names the lender as the target (Afreximbank) and the other the borrower
                    # (AMUFERT S.A): the borrower is the company in the deal.
                    elif isinstance(dt, str) and isinstance(merged.get("target"), str) \
                            and deals_mod._is_named_lender(merged["target"]) and not deals_mod._is_named_lender(dt):
                        merged["target"] = dt
                out[keep["id"]] = merged
                out[drop["id"]] = {**out.get(drop["id"], drop), "merged_into": keep["id"]}
                absorbed.add(drop["id"])


async def _collect_opportunities(items: list[dict], existing: dict[str, dict], merged: dict[str, dict],
                                  search: bool = True) -> dict[str, dict]:
    """Investment opportunities from their own searches and from this run's headlines, combined with stored ones.
    A headline the deal extractor also stored as a new transaction is dropped from the deals, so it is never shown
    twice. Never fails the ingestion: a failed search only means fewer opportunities this run."""
    from src.engines import opportunities as opp_mod
    import asyncio
    searched = []
    try:
        if search:                                        # a company backfill reads only its own headlines
            searched = await asyncio.wait_for(opp_mod.collect("when:7d"), timeout=90)
    except Exception as e:                                # noqa: BLE001
        log.warning("opportunity searches failed: %s", e)
    records = opp_mod.merge_into(opp_mod.extract_all([*items, *searched]), existing.values())
    titles = {r["headline"] for r in records}
    for key in [k for k, d in merged.items() if k not in existing and d.get("headline") in titles
                and d.get("record_type") != "investment_opportunity"]:
        del merged[key]
    log.info("opportunities: %d searched items, %d records written", len(searched), len(records))
    return {r["id"]: r for r in records}


@router.get("/api/cron/ingest")
async def cron_ingest(
    request: Request,
    month: Optional[str] = Query(default=None, pattern=r"^20[1-9][0-9]-(0[1-9]|1[0-2])$"),
    company: Optional[str] = Query(default=None, min_length=2, max_length=60, pattern=r"^[\w .&'-]+$"),
    since: Optional[date] = Query(default=None),
    until: Optional[date] = Query(default=None),
    country: Optional[str] = Query(default=None, pattern=r"^[A-Za-z]{2}$"),
) -> dict:
    """Refresh recent news, or backfill one bounded calendar month (from 2010) without sending stale alerts. With
    company, since and until: backfill the reports that name one company in that window (at most a year)."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    from src.engines import market_feed
    if company:
        if not since or not until or since < HISTORY_START or until > datetime.now(timezone.utc).date():
            raise HTTPException(400, "A company backfill needs since and until dates inside the history range.")
        from src.data.africa_countries import get as _get_country
        home = _get_country(country) if country else None
        if not home:
            raise HTTPException(400, "A company backfill needs the company's African country as a two-letter code.")
        try:
            items = await market_feed.collect_company_history(company, since, until, home.iso2)
        except (RuntimeError, ValueError) as exc:
            log.error("company history collection failed for %s: %s", company, exc)
            raise HTTPException(502, f"Company history collection failed for {company}; the backfill can be retried.")
        month = "company"                       # the stricter historical bar and no stale alerts apply
    elif month:
        month_start = datetime.strptime(month, "%Y-%m").date()
        if month_start < HISTORY_START:
            raise HTTPException(400, f"History starts in {HISTORY_START:%B %Y}.")
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_end = min(next_month - timedelta(days=1), datetime.now(timezone.utc).date())
        if month_start > month_end:
            raise HTTPException(400, "That month has not started yet.")
        try:
            items = await market_feed.collect_historical(month_start, month_end)
        except (RuntimeError, ValueError) as exc:
            log.error("historical deal collection failed for %s: %s", month, exc)
            raise HTTPException(502, f"Historical collection failed for {month}; the backfill can be retried.")
    else:
        # Re-scan a rolling week because news sources can index stories late.
        items = await market_feed.collect("when:7d")
        try:
            items = items + market_feed.regulatory_items()      # deals a competition authority has notified or cleared
        except Exception as exc:                                  # noqa: BLE001 - the press feeds still run
            log.warning("regulatory filings unavailable this run: %s", exc)
    new_deals, new_events = market_feed.to_deals(items), market_feed.to_events(items)
    if company:
        for d in new_deals:                       # the country the operator named, where the headline names none
            if not d.get("country"):
                d["country"], d["countries"] = home.iso2, [home.iso2]
    _cache.clear()
    existing = {d["id"]: d for d in await run_in_threadpool(_load, "deals")}
    new_deals = deals_mod.resolve_duplicates(new_deals, existing)
    if month:
        # Backfilled history clears a stricter bar; held-back records are kept, marked, for audit.
        for d in new_deals:
            if d["id"] not in existing:
                reason = deals_mod.history_exclusion(d.get("headline", ""),
                                                     [d.get("target"), d.get("buyer"), *(d.get("investors") or [])],
                                                     [s.get("publisher") for s in d.get("sources") or []],
                                                     placed_by_operator=bool(company))
                if reason:
                    d["excluded"] = reason
        for e in new_events:
            reason = deals_mod.history_exclusion(e.get("headline", ""), [e.get("company")],
                                                 [e.get("publisher"), *(s.get("publisher") for s in e.get("sources") or [])])
            if reason:
                e["excluded"] = reason
    merged = deals_mod.merge_all(new_deals, into={k: existing[k] for k in {d["id"] for d in new_deals} if k in existing})
    reclassified = _reclassify_stored(existing, merged)
    merged.update(reclassified)
    if not month:
        merged.update(await _collect_opportunities(items, existing, merged))
    elif company:
        # A company's history also holds the mandates and solicitations that name it (an arranger signed in November).
        merged.update(await _collect_opportunities(items, existing, merged, search=False))
    # Each publisher's wording of a story is one event: later reports point at the first.
    from src.engines import event_dedup
    stored_events = {e["id"]: e for e in await run_in_threadpool(_load, "events")}
    new_events = await run_in_threadpool(event_dedup.resolve, new_events, stored_events)
    # Arabic headlines get an English rendering: today's first, then a batch of stored ones each run.
    from src.engines import headline_translate
    queued = {e["id"]: e for e in new_events}
    backlog = [e for e in stored_events.values() if e["id"] not in queued and not e.get("merged_into")
               and not e.get("excluded")]
    import asyncio
    try:
        translated = await asyncio.wait_for(
            run_in_threadpool(headline_translate.add_translations, [*new_events, *backlog]), timeout=60)
    except asyncio.TimeoutError:
        translated = []                                 # left for the next run
    for e in translated:
        queued[e["id"]] = e
    new_events = list(queued.values())
    async with httpx.AsyncClient(timeout=60) as client:
        r1 = await _rpc(client, "upsert_deals", {"p_rows": list(merged.values())})
        if r1.status_code != 200:
            log.error("deal ingestion write failed: status=%s body=%s", r1.status_code, r1.text[:300])
            raise HTTPException(502, "Deal ingestion failed while saving records. The scheduled run must be retried.")
        r2 = await _rpc(client, "upsert_events", {"p_rows": new_events})
        if r2.status_code != 200:
            log.error("event ingestion write failed: status=%s body=%s", r2.status_code, r2.text[:300])
            raise HTTPException(502, "Event ingestion failed while saving records. The scheduled run must be retried.")
        hooks = await _rpc(client, "deliverable_watchlists", {})
        recipients_response = await _rpc(client, "watchlist_email_recipients", {})
    recipients: dict[str, list[dict]] = {}
    if recipients_response.status_code == 200:
        for row in recipients_response.json() or []:
            recipients.setdefault(str(row["watchlist_id"]), []).append(row)
    else:
        log.warning("watchlist email recipients lookup failed: status=%s", recipients_response.status_code)
    emails_sent = 0
    if hooks.status_code != 200:
        log.warning("watchlist webhook lookup failed after successful ingestion: status=%s body=%s",
                    hooks.status_code, hooks.text[:300])
    delivered = 0
    watchlists = hooks.json() if hooks.status_code == 200 and not month else []
    price_quotes, price_venues = (await run_in_threadpool(_daily_quotes)
                                  if any(w.get("price_move_pct") for w in watchlists) else ({}, {}))
    followed = sorted({c.upper() for w in watchlists for c in (w.get("countries") or []) if isinstance(c, str)})
    country_sig = await _country_signals(followed) if followed else {}
    signal_day = datetime.now(timezone.utc).date().isoformat()
    # Historical backfills populate the database silently; never send stale alerts.
    for wl in watchlists:
        if not watch.delivery_due(wl.get("delivery_frequency", "daily"), last_delivered_at=wl.get("last_delivered_at")):
            continue
        use_webhook = bool(wl.get("webhook_url")) and _public_host(wl["webhook_url"])
        subscribers = recipients.get(str(wl["id"]), [])
        if not use_webhook and not subscribers:
            continue
        if wl.get("delivery_frequency") == "weekly" and wl.get("last_delivered_at"):
            last_delivery = datetime.fromisoformat(wl["last_delivered_at"].replace("Z", "+00:00"))
            baseline_since = (last_delivery - timedelta(days=7)).date().isoformat()
        else:
            baseline_since = (wl.get("last_delivered_at") or
                              (datetime.now(timezone.utc) - timedelta(days=7)).isoformat())[:10]
        # Re-check a rolling 90-day window so material corrections to an older record
        # can be surfaced without re-sending every unchanged alert each day.
        candidates_alerts = watch.matches(
            wl, new_events, list(merged.values()),
            since=(date.today() - timedelta(days=90)).isoformat(),
        ) + watch.price_moves(wl, price_quotes, price_venues) + watch.country_signals(wl, country_sig, signal_day)
        if not candidates_alerts:
            continue
        candidates = [
            {"alert_key": f"{a['kind']}:{a['id']}", "fingerprint": watch.alert_fingerprint(a)}
            for a in candidates_alerts
        ]
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                unseen_response = await _rpc(client, "unseen_watchlist_alerts", {
                    "p_id": wl["id"], "p_candidates": candidates,
                })
            if not unseen_response.is_success:
                log.warning("watchlist duplicate-suppression lookup failed for %s: %s",
                            wl["id"], unseen_response.status_code)
                continue
            unseen_rows = unseen_response.json() or []
        except httpx.HTTPError as exc:
            log.warning("watchlist duplicate-suppression lookup failed for %s: %s",
                        wl["id"], type(exc).__name__)
            continue
        changes = {row["alert_key"]: bool(row.get("is_update")) for row in unseen_rows}
        alerts = []
        for alert in candidates_alerts:
            key = f"{alert['kind']}:{alert['id']}"
            if key not in changes:
                continue
            # On first rollout, don't blast the full 90-day history. Existing alert
            # identities can still reappear if their material fingerprint changed.
            if not changes[key] and (alert.get("day") or "") < baseline_since:
                continue
            alerts.append({**alert, "change_type": "updated" if changes[key] else "new"})
        if not alerts:
            continue
        candidates_to_record = [
            {"alert_key": f"{a['kind']}:{a['id']}", "fingerprint": watch.alert_fingerprint(a)}
            for a in alerts
        ]
        batch_key = watch.delivery_idempotency_key(wl["id"], alerts)
        result = {"delivered": False}
        if use_webhook:
            link = _watch_link(wl["id"])
            body = chat_formats.payload(wl["webhook_url"], wl, alerts, link, watch.webhook_payload(wl, alerts, link))
            result = await watch.deliver_webhook(wl["webhook_url"], body, batch_key)
        email_result = {"sent": 0, "error": None}
        if subscribers:
            async with httpx.AsyncClient() as mail_client:
                for sub in subscribers:
                    unsubscribe = email_alerts.unsubscribe_link(sub["unsubscribe_token"])
                    subject, html_body, text_body = email_alerts.render(
                        wl, alerts, _watch_link(wl["id"]), unsubscribe, sub.get("display_name"))
                    sent = await email_alerts.send(
                        mail_client, sub["email"], subject, html_body, text_body, unsubscribe,
                        email_alerts.idempotency_key(batch_key, sub["unsubscribe_token"]))
                    if sent["sent"]:
                        email_result["sent"] += 1
                    else:
                        email_result["error"] = sent["error"]
            emails_sent += email_result["sent"]
        # Alerts count as delivered when any channel delivered them, so email subscribers never get repeats
        # because a webhook on the same watchlist is failing.
        any_delivered = bool(result["delivered"]) or email_result["sent"] > 0
        try:
            async with httpx.AsyncClient(timeout=15) as client:
                if use_webhook:
                    saved = await _rpc(client, "record_watchlist_delivery", {
                        "p_id": wl["id"], "p_delivered": result["delivered"],
                        "p_attempt_count": result["attempts"], "p_http_status": result["status_code"],
                        "p_alert_count": len(alerts), "p_error_code": result["error"],
                    })
                    if not saved.is_success:
                        log.warning("watchlist delivery outcome could not be recorded: %s", saved.status_code)
                if subscribers:
                    saved = await _rpc(client, "record_watchlist_email_delivery", {
                        "p_id": wl["id"], "p_delivered": email_result["sent"] > 0,
                        "p_recipient_count": len(subscribers), "p_alert_count": len(alerts),
                        "p_error_code": email_result["error"],
                    })
                    if not saved.is_success:
                        log.warning("watchlist email outcome could not be recorded: %s", saved.status_code)
                if any_delivered:
                    recorded = await _rpc(client, "record_watchlist_alerts_delivered", {
                        "p_id": wl["id"], "p_candidates": candidates_to_record,
                    })
                    if not recorded.is_success:
                        log.warning("delivered alert fingerprints could not be recorded: %s", recorded.status_code)
        except httpx.HTTPError as exc:
            log.warning("watchlist delivery outcome logging failed for %s: %s", wl["id"], type(exc).__name__)
        if result["delivered"]:
            delivered += 1
    _cache.clear()
    return {"status": "ok", "mode": f"backfill:{month}" if month else "rolling-7d",
            "refreshed_at": datetime.now(timezone.utc).isoformat(),
            "headlines": len(items), "deals_detected": len(new_deals), "deals_saved": r1.json(),
            "events_detected": len(new_events), "events_saved": r2.json(), "deals_reclassified": len(reclassified),
            "headlines_translated": len(translated),
            "webhooks_delivered": delivered, "webhook_lookup_ok": hooks.status_code == 200,
            "alert_emails_sent": emails_sent, "email_configured": bool(email_alerts.api_key()),
            "alerts_suppressed": bool(month)}


# ── African equity markets ───────────────────────────────────────────────────

_markets_cache: dict[str, tuple[float, dict]] = {}
_MARKETS_TTL = 1800  # snapshots change hourly at most; each read is ~0.1 MB of database egress


# Database egress: the daily kinds (closing quotes, indices, FX, instruments) are written once a weekday evening, and
# intraday quotes once an hour in market hours, yet each read downloads up to 350 kB. The response body of each kind is
# therefore kept for a time that fits how often it changes, and a copy is kept on disk so a restart does not read
# them all again. A job that writes a snapshot calls _snapshot_forget() so the next read sees the new rows.
_SNAPSHOT_TTL = {"quotes": 7200, "indices": 7200, "fx": 7200, "instruments": 7200, "intraday": 1800}
_snapshot_raw: dict[str, tuple[float, bytes]] = {}      # kind -> (wall-clock time it was read, response body)
# Set only on the server (never on a scheduled job's runner, whose cache directory is restored between runs: a job
# that records a snapshot must read the stored one, not a copy from hours ago). Unset: kept in memory only.
_SNAPSHOT_DIR = os.environ.get("DEAL_INTEL_SNAPSHOT_CACHE_DIR", "").strip()


def _snapshot_disk_file(kind: str) -> Optional[Path]:
    return Path(_SNAPSHOT_DIR) / f"snapshot_{re.sub(r'[^a-z]+', '_', kind.lower())}.json" if _SNAPSHOT_DIR else None


def _snapshot_cached(kind: str) -> Optional[bytes]:
    """The kept response body for a kind while it is younger than its time-to-live, else None."""
    ttl = _SNAPSHOT_TTL.get(kind, 1800)
    hit = _snapshot_raw.get(kind)
    path = _snapshot_disk_file(kind)
    if hit is None and path is not None:
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(saved.get("read_at"), (int, float)) and isinstance(saved.get("body"), str):
                hit = (float(saved["read_at"]), saved["body"].encode("utf-8"))
                _snapshot_raw[kind] = hit
        except (OSError, ValueError):
            hit = None
    if hit is not None and 0 <= time.time() - hit[0] < ttl:
        return hit[1]
    return None


def _snapshot_keep(kind: str, body: bytes) -> None:
    """Keep a successful response body, in memory and (when a cache directory is set) on disk; never raises."""
    now = time.time()
    _snapshot_raw[kind] = (now, body)
    path = _snapshot_disk_file(kind)
    if path is None:
        return
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps({"read_at": now, "body": body.decode("utf-8")}, separators=(",", ":")), encoding="utf-8")
        tmp.replace(path)
    except (OSError, UnicodeDecodeError) as e:
        log.warning("could not keep a disk copy of the %s snapshot: %s", kind, e)


def _snapshot_forget() -> None:
    """After a snapshot is written: drop every kept body, so the next read comes from the database."""
    _snapshot_raw.clear()
    if _SNAPSHOT_DIR:
        for path in Path(_SNAPSHOT_DIR).glob("snapshot_*.json"):
            try:
                path.unlink()
            except OSError:
                pass


def _snapshot_rows(kind: str):
    """The list_market_snapshots rows for a kind: from the kept copy while it is fresh, else through the CDN (one
    database read per kind per hour) when it is available, else from the database. Returns the response."""
    body = _snapshot_cached(kind)
    if body is not None:
        return httpx.Response(200, content=body, headers={"content-type": "application/json"},
                              request=httpx.Request("POST", "https://snapshot-cache.invalid/"))
    from src import visible_cdn
    if visible_cdn.available() and API_SECRET:
        try:
            r = visible_cdn.fetch_snapshot(API_SECRET, kind)
            if r.status_code == 200:
                _snapshot_keep(kind, r.content)
                return r
            log.warning("snapshot %s through the CDN returned %s", kind, r.status_code)
        except httpx.HTTPError as e:
            visible_cdn.failed()
            log.warning("snapshot %s through the CDN failed, reading the database: %s", kind, e)
    r = _rpc_sync("list_market_snapshots", {"p_kind": kind})
    if r.status_code == 200:
        _snapshot_keep(kind, r.content)
    return r


def _daily_quotes() -> tuple[dict[str, list[dict]], dict[str, dict]]:
    """The latest daily closes per exchange (no intraday overlay) and each exchange's name and currency, for
    price-move alerts. Empty when the store cannot be read: price alerts are skipped, news alerts still go out."""
    from src.engines import markets
    meta = {k: {"name": e.name, "currency": e.currency} for k, e in markets.EXCHANGES.items()}
    hit = _markets_cache.get("daily_quotes")
    if hit and time.monotonic() - hit[0] < _MARKETS_TTL:
        return hit[1], meta
    if not _configured():
        return (markets.load_local().get("quotes") or {}), meta
    try:
        r = _snapshot_rows("quotes")
    except httpx.HTTPError as e:
        log.warning("daily quotes for price alerts unavailable: %s", e)
        return {}, meta
    if r.status_code != 200:
        log.warning("daily quotes for price alerts unavailable: %s", r.status_code)
        return {}, meta
    quotes = markets.from_rows(r.json() or [], [], [])["quotes"]
    _markets_cache["daily_quotes"] = (time.monotonic(), quotes)
    return quotes, meta


def _market_snapshot() -> dict:
    """The latest stored snapshot of every exchange's quotes, the indices and FX."""
    from src.engines import markets
    hit = _markets_cache.get("snapshot")
    if hit and time.monotonic() - hit[0] < _MARKETS_TTL:
        return hit[1]
    if not _configured():
        snap = markets.load_local()
    else:
        parts = {}
        for kind in ("quotes", "indices", "fx"):
            r = _snapshot_rows(kind)
            if r.status_code != 200:
                log.error("market snapshot read failed: %s %s", r.status_code, r.text[:300])
                if hit:
                    return hit[1]
                raise HTTPException(503, "Market data store is unavailable.")
            parts[kind] = r.json() or []
        snap = markets.from_rows(parts["quotes"], parts["indices"], parts["fx"])
        today = datetime.now(timezone.utc).date().isoformat()
        r = _snapshot_rows("intraday")
        if r.status_code == 200:
            snap["intraday"] = {row["scope"]: row.get("payload") or {} for row in r.json() or []
                                if str(row.get("snapshot_date")) == today}
        else:
            log.warning("intraday read failed, serving daily closes: %s %s", r.status_code, r.text[:300])
    markets.apply_intraday(snap, snap.get("intraday") or {})
    # Index levels Yahoo carries replace an older stored level (the listing site that supplied them went offline
    # on 29 October); reading them here, at most once per cache period, keeps them current between snapshots.
    try:
        stored = {i["exchange"]: i for i in snap.get("indices") or []}
        for i in markets.yahoo_indices():
            if not stored.get(i["exchange"]) or (stored[i["exchange"]].get("date") or "") < i["date"]:
                stored[i["exchange"]] = i
        snap["indices"] = sorted(stored.values(), key=lambda i: i["exchange"])
    except Exception as e:                                # noqa: BLE001
        log.warning("Yahoo index refresh skipped: %s", e)
    _markets_cache["snapshot"] = (time.monotonic(), snap)
    return snap


@router.get("/api/cron/market-snapshot")
async def cron_market_snapshot(request: Request) -> dict:
    """Record today's quotes for every exchange, the benchmark indices and dollar exchange rates."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    from src.engines import markets
    try:
        previous = await run_in_threadpool(_market_snapshot)
    except HTTPException:
        previous = {}                                   # no earlier snapshot to compare with
    snap = await run_in_threadpool(lambda: markets.build_snapshot(previous=previous))
    markets.fill_daily_change(snap, previous)
    # Indices no source published today are carried forward from the stored level and the daily closes it was set
    # at (not the intraday-adjusted copy above, whose prices are today's).
    try:
        daily, _venues = await run_in_threadpool(_daily_quotes)
        markets.chain_indices(snap, (previous or {}).get("indices") or [], daily)
    except Exception as e:                                # noqa: BLE001
        log.warning("index chaining skipped: %s", e)
    rows = markets.snapshot_rows(snap)
    if not rows:
        raise HTTPException(502, "No market source answered; nothing was recorded.")
    if not _configured():
        markets.save_local(snap)
        written = len(rows)
    else:
        r = await run_in_threadpool(_rpc_sync, "upsert_market_snapshots", {"p_rows": rows}, 60)
        if not r.is_success:
            log.error("market snapshot write failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Could not persist the market snapshot.")
        written = r.json()
    _markets_cache.clear()
    _snapshot_forget()
    _directory_cache.clear()
    return {"status": "ok", "rows_written": written,
            "exchanges": {k: len(v) for k, v in snap["quotes"].items()},
            "indices": len(snap["indices"]), "currencies": len(snap["fx"].get("rates") or {}),
            "failed": snap["errors"], "fallback_sources": snap.get("fallback_sources") or {}}


@router.get("/api/cron/capture-prices")
async def cron_capture_prices(request: Request) -> dict:
    """Store the NGX and NSE daily closes the exchanges' price lists show now (and the NGX index). Idempotent per
    listing and day, so it runs several times a day: a run GitHub drops or starts early no longer loses a day."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    if not _configured():
        raise HTTPException(503, "The API is not configured.")
    from src.tools.african_prices import snapshot_rows
    rows = await run_in_threadpool(snapshot_rows)
    if not rows:
        raise HTTPException(502, "No price list answered; nothing was stored.")
    saved = 0
    for i in range(0, len(rows), 500):
        r = await run_in_threadpool(_rpc_sync, "save_prices", {"p_rows": rows[i:i + 500]}, 60)
        if r.status_code != 200:
            log.error("save_prices failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Could not store the closes.")
        saved += int(r.json() or 0)
    days = sorted({(x["market"], x["day"]) for x in rows if not str(x["symbol"]).startswith("^")})
    return {"status": "ok", "rows_saved": saved, "days": [f"{m} {d}" for m, d in days]}


@router.get("/api/cron/market-instruments")
async def cron_market_instruments(request: Request) -> dict:
    """ETFs, Treasury bills, bonds, policy rates, deposit rates and unlisted funds: run apart from the quote
    snapshot so a slow central bank site cannot push either past the function's time limit."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    return {"status": "ok", **(await run_in_threadpool(_record_instruments, True))}


@router.get("/api/cron/market-intraday")
async def cron_market_intraday(request: Request) -> dict:
    """Delayed intraday quotes for the exchanges with a free intraday source, during trading hours."""
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    from src.engines import markets
    snap = await run_in_threadpool(_market_snapshot)
    notes: dict = {}
    intraday = await run_in_threadpool(markets.build_intraday, snap, None, None, notes)
    instruments = await run_in_threadpool(_record_instruments, False)
    if not intraday:
        return {"status": "ok", "rows_written": 0, "instruments": instruments, "intraday_notes": notes,
                "note": "no exchange has quotes from today's session yet"}
    rows = markets.intraday_rows(intraday)
    if not _configured():
        markets.save_local_intraday(intraday)
        written = len(rows)
    else:
        r = await run_in_threadpool(_rpc_sync, "upsert_market_snapshots", {"p_rows": rows}, 60)
        if not r.is_success:
            log.error("intraday write failed: %s %s", r.status_code, r.text[:300])
            raise HTTPException(502, "Could not persist intraday quotes.")
        written = r.json()
    _markets_cache.clear()
    _snapshot_forget()
    _directory_cache.clear()
    return {"status": "ok", "rows_written": written, "instruments": instruments, "intraday_notes": notes,
            "exchanges": {k: len(v["rows"]) for k, v in intraday.items()}}


def _record_instruments(with_tbills: bool) -> dict:
    """ETF quotes, and on the daily run the Treasury bill auctions; a source failing is reported, not raised."""
    from src.engines import instruments
    instruments.take_errors()                                   # start this run's failure list empty
    instruments.take_refusals()
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        etfs = instruments.build_etfs(client)
        today = datetime.now(timezone.utc).date().isoformat()
        etfs = etfs if any(r.get("date") == today for r in etfs["rows"]) or with_tbills else None
        tbills = instruments.build_tbills(client) if with_tbills else {}
        policy = instruments.build_policy_rates(client) if with_tbills else None
        extra = instruments.build_funds_and_deposits(client) if with_tbills else None
    rows = instruments.instrument_rows(etfs, tbills)
    if policy and policy["rows"]:
        rows.append({"snapshot_date": policy["captured_at"][:10], "kind": "instruments", "scope": "policy_rates",
                     "captured_at": policy["captured_at"], "payload": policy})
    if extra and (extra["deposits"] or extra["funds"]):
        rows.append({"snapshot_date": extra["captured_at"][:10], "kind": "instruments", "scope": "funds_deposits",
                     "captured_at": extra["captured_at"], "payload": extra})
    summary = {"etfs": len((etfs or {}).get("rows") or []),
               "deposits": len((extra or {}).get("deposits") or []),
               "funds": sum(len(f["rows"]) for f in (extra or {}).get("funds") or []), "tbills": {c: len(b["rows"]) for c, b in tbills.items()},
               "policy_rates": [r["country"] for r in (policy or {}).get("rows") or []],
               "source_failures": instruments.take_errors(),
               "source_refusals": instruments.take_refusals()}
    if not rows:
        return {**summary, "written": 0}
    if not _configured():
        instruments.save_local(rows)
    else:
        r = _rpc_sync("upsert_market_snapshots", {"p_rows": rows}, 60)
        if not r.is_success:
            log.error("instruments write failed: %s %s", r.status_code, r.text[:300])
            return {**summary, "written": 0, "error": "write failed"}
    _markets_cache.pop("instruments", None)
    _snapshot_forget()
    return {**summary, "written": len(rows)}


def _instruments() -> dict[str, dict]:
    """The latest stored block per instrument scope (etf_jse, tbill_ng, tbill_ke)."""
    from src.engines import instruments
    hit = _markets_cache.get("instruments")
    if hit and time.monotonic() - hit[0] < _MARKETS_TTL:
        return hit[1]
    if not _configured():
        blocks = instruments.load_local()
    else:
        r = _snapshot_rows("instruments")
        if r.status_code != 200:
            log.warning("instruments read failed: %s %s", r.status_code, r.text[:300])
            return hit[1] if hit else {}
        blocks = {row["scope"]: row.get("payload") or {} for row in r.json() or []}
    blocks = instruments.merge_runner_blocks(blocks)
    _markets_cache["instruments"] = (time.monotonic(), blocks)
    return blocks


@router.get("/api/markets/instruments")
async def markets_instruments() -> dict:
    """Investments beyond single shares: JSE ETFs, Treasury bill auctions, listed property and policy rates."""
    from src.engines import country_risk, instruments
    blocks = await run_in_threadpool(_instruments)
    try:
        snap = await run_in_threadpool(_market_snapshot)
    except HTTPException:
        snap = {}
    return {
        "etfs": {**(blocks.get("etf_jse") or {}),
                 "rows": [r if r.get("exchange") else {**r, "exchange": "jse"}
                          for r in (blocks.get("etf_jse") or {}).get("rows") or []] + instruments.nse_etfs(snap)},
        "tbills": sorted((b for k, b in blocks.items() if k.startswith("tbill_") and b.get("rows")),
                         key=lambda b: b.get("country_name") or b.get("country") or ""),
        "property": instruments.listed_property(snap)[:60],
        "deposits": (blocks.get("funds_deposits") or {}).get("deposits") or [],
        "funds": (blocks.get("funds_deposits") or {}).get("funds") or [],
        "policy_rates": instruments.policy_rates(country_risk.load_current_signals_snapshot(), blocks.get("policy_rates")),
        "method": ("ETF prices: JSE funds are Yahoo Finance delayed quotes; Lagos funds come from the NGX's ETF price "
                   "list, which gives no trade date, so they are dated by the day captured; Nairobi funds come from the "
                   "daily Nairobi price list. Treasury bill rates are the "
                   "latest auction results each central bank or regional market publishes (web pages, data feeds or "
                   "PDF releases), checked against the source's own prices where it publishes them; for Cameroon, "
                   "Congo and Gabon they are the short end of the BEAC's monthly yield curve. Bonds are auctioned "
                   "issues, benchmark closing yields or yield-curve points, each labelled. Policy rates are read from "
                   "the central bank where it publishes one, otherwise from a third-party feed marked unconfirmed. "
                   "Bank deposit rates are central bank published averages (Kenya, Morocco). Unlisted funds are "
                   "the Capital Markets Authority's quarterly assets under management for Kenyan unit trusts. "
                   "Property shares come from the daily equity snapshot. Each figure carries its date."),
    }


@router.get("/api/markets/overview")
async def markets_overview() -> dict:
    """Exchange tiles, movers, most traded, sector moves and currency moves across 16 African exchanges."""
    from src.engines import markets
    return markets.overview(await run_in_threadpool(_market_snapshot))


@router.get("/api/markets/country/{iso2}")
async def markets_country(iso2: Annotated[str, PathParam(min_length=2, max_length=2, pattern="^[A-Za-z]{2}$")]) -> dict:
    """The exchanges of one country: index tile, freshness counts, a sector view calculated from the exchange's own
    prices (not an official index) and its movers. An empty list for a country with no exchange we cover."""
    from src.engines import markets
    return markets.country_markets(await run_in_threadpool(_market_snapshot), iso2)


_NGX_WEEK_TTL = 600
_ngx_week_cache: dict[str, tuple[float, dict]] = {}
_ngx_indices_cache: dict[str, tuple[float, dict]] = {}


def ngx_official_indices() -> dict:
    """NGX's official index table, read from its Daily Official List PDFs (cached ten minutes; a failure is kept one
    minute and returned as unavailable, never as old numbers presented as current)."""
    import httpx
    from src.engines import instruments, ngx_indices
    hit = _ngx_indices_cache.get("t")
    if hit and time.monotonic() - hit[0] < (_NGX_WEEK_TTL if hit[1].get("available") else 60):
        return hit[1]

    def get(url: str) -> Optional[bytes]:
        r = client.get(url)
        if r.status_code == 200 and "pdf" in r.headers.get("content-type", ""):
            document_forensics.observe(r.content, url)
            return r.content
        return None

    try:
        with httpx.Client(timeout=20, follow_redirects=True, headers={"User-Agent": "DealIntelligence/1.0"}) as client:
            series = ngx_indices.fetch(get, instruments.pdf_text, datetime.now(timezone.utc).date())
        out = ngx_indices.table(series, datetime.now(timezone.utc).date())
    except Exception as e:
        log.warning("NGX official indices failed: %r", e)
        out = {"available": False, "note": "NGX's official index list could not be read just now."}
    _ngx_indices_cache["t"] = (time.monotonic(), out)
    return out


@router.get("/api/markets/ngx/indices")
async def markets_ngx_indices() -> dict:
    """The exchange's own index closes: All Share, the five sector indices (Banking, Insurance, Consumer goods, Oil and
    gas, Industrial) and the other NGX indices, with day and five-day change, from the Daily Official List."""
    return await run_in_threadpool(ngx_official_indices)


def market_week_data(market: str = "ngx") -> dict:
    """The week in review of one exchange (see ngx_week.MARKETS), built from its stored daily closes, index levels, latest quotes
    and the live deal records of its country."""
    from src.engines import markets, ngx_week
    cfg = ngx_week.MARKETS[market]
    hit = _ngx_week_cache.get(market)
    if hit and time.monotonic() - hit[0] < _NGX_WEEK_TTL:
        return hit[1]
    if not _configured():
        raise HTTPException(503, "The weekly review is not available here.")
    since = (datetime.now(timezone.utc).date() - timedelta(days=21)).isoformat()
    r = _rpc_sync("market_week_data", {"p_market": market, "p_country": cfg["country"], "p_since": since}, timeout=45)
    if r.status_code != 200:
        log.error("market_week_data failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(503, "The weekly review is temporarily unavailable.")
    quotes = [q for q in markets.enrich(_market_snapshot()) if q["exchange"] == market]
    week = ngx_week.build(r.json() or {}, quotes, datetime.now(timezone.utc).date(), market)
    week["text"] = ngx_week.summary_text(week)
    week["generated_at"] = datetime.now(timezone.utc).isoformat()
    _ngx_week_cache[market] = (time.monotonic(), week)
    return week


def ngx_week_data() -> dict:
    return market_week_data("ngx")


@router.get("/api/markets/{market}/week")
async def markets_week(market: Annotated[str, PathParam(pattern="^(ngx|nse|jse|egx|bvc|brvm|bvmt|sem|gse)$")]) -> dict:
    """The last five trading days on a covered exchange (NGX, NSE Kenya, JSE, EGX, BVC, BRVM, BVMT, SEM, GSE): index, movers, what moved
    the index, sectors (our calculation) and the deals that touched listed companies, each with its sources. Plus a
    plain-text recap. Nairobi's window is calendar based because its stored history has gaps."""
    return await run_in_threadpool(market_week_data, market)


@router.get("/api/cron/ngx-week-digest")
async def cron_ngx_week_digest(request: Request, dry_run: bool = False) -> dict:
    """Email the owner the NGX week in review and the exchange's own sector closes (Monday morning). Nothing goes to
    subscribers: it is a draft of the numbers for the owner to check and post."""
    from src.engines import ngx_digest
    if not _authorized_cron(request):
        raise HTTPException(401, "Unauthorized")
    _ngx_week_cache.pop("ngx", None)
    week = await run_in_threadpool(market_week_data, "ngx")
    if not week.get("available"):
        raise HTTPException(503, f"No digest sent: {week.get('reason') or 'the week could not be built'}")
    _ngx_indices_cache.pop("t", None)
    official = await run_in_threadpool(ngx_official_indices)
    subject, page, text = ngx_digest.render(week, official)
    if dry_run:
        return {"dry_run": True, "subject": subject, "text": text}
    async with httpx.AsyncClient() as client:
        sent = await email_alerts.send(client, email_alerts.reply_to(), subject, page, text, None,
                                       f"ngx-week-digest-{week['to']}", tags=["ngx-week-digest"])
    if not sent.get("sent"):
        raise HTTPException(502, f"The digest could not be sent: {sent.get('error')}")
    return {"sent": True, "to": "owner inbox", "subject": subject}


@router.get("/api/markets/stablecoins")
async def markets_stablecoins() -> dict:
    """Local USDT rates against the official dollar rate, with the premium (cached ten minutes)."""
    from src.engines import stablecoins
    hit = _markets_cache.get("stablecoins")
    # A result missing a covered market (every source for it failed) is kept one minute, not ten, so a passing
    # outage is not served for long.
    if hit and time.monotonic() - hit[0] < (600 if hit[1].get("complete") else 60):
        return hit[1]
    snap = await run_in_threadpool(_market_snapshot)
    out = await run_in_threadpool(stablecoins.fetch, (snap.get("fx") or {}).get("rates") or {})
    if out["rates"]:
        _markets_cache["stablecoins"] = (time.monotonic(), out)
    return out


@router.get("/api/markets/screener")
async def markets_screener(
    exchange: Optional[str] = Query(None, max_length=8), sector: Optional[str] = Query(None, max_length=60),
    min_mcap_usd: Optional[float] = Query(None, ge=0), q: Optional[str] = Query(None, max_length=80),
    sort: Literal["mcap", "chg_1d", "ytd", "value", "name", "pe", "dividend"] = "mcap",
    include_stale: bool = False, limit: int = Query(100, ge=1, le=500), offset: int = Query(0, ge=0, le=100_000),
    securities: Literal["shares", "preference", "notes", "dollar_lines", "all"] = "shares",
    request: Request = None,
):
    """Listings across every exchange, filtered and sorted, one page at a time (ordinary shares by default). Pages
    larger than 100 rows are the CSV export: a paid feature, and never cached at the edge."""
    from src.engines import markets
    bulk = request is not None and limit > 100
    if bulk:
        from src import plans
        await plans.check_export(request)
    snap = await run_in_threadpool(_market_snapshot)
    out = markets.screener(snap, exchange=exchange, sector=sector, min_mcap_usd=min_mcap_usd, q=q, sort=sort,
                           include_stale=include_stale, limit=limit, offset=offset, securities=securities)
    if bulk:
        from fastapi.responses import JSONResponse
        return JSONResponse(out, headers={"Cache-Control": "private, no-store"})
    return out


@router.get("/api/markets/search")
async def markets_search(q: str = Query(..., min_length=2, max_length=80), limit: int = Query(10, ge=1, le=25)) -> dict:
    """Listed shares matching a company name or ticker."""
    from src.engines import markets
    return {"results": markets.search(await run_in_threadpool(_market_snapshot), q, limit=limit)}


class PriceItem(BaseModel):
    name: str = Field("", max_length=120)
    ticker: str = Field("", max_length=24)
    country: str = Field("", max_length=60)
    currency: str = Field("", max_length=3)


class PriceRequest(BaseModel):
    items: list[PriceItem] = Field(..., min_length=1, max_length=200)


@router.post("/api/markets/prices")
async def markets_prices(body: PriceRequest) -> dict:
    """Latest close for each holding (by ticker, else by name) and dollar rates, for pricing a portfolio."""
    from src.engines import markets
    snap = await run_in_threadpool(_market_snapshot)

    def one(item: PriceItem) -> Optional[dict]:
        country = None
        if item.country:
            found = ac.get(item.country) or next(iter(ac.countries_in_text(item.country)), None)
            country = found.iso2 if found else None
        ticker = item.ticker.strip().upper()
        exchange = company_profile.exchange_of(ticker)
        hit = None
        if exchange:
            hit = markets.quote(snap, exchange, ticker)
        elif ticker:
            hit = next((r for r in markets.search(snap, ticker, limit=10)
                        if r["symbol"] == ticker and (not country or r["country"] == country)), None)
        if not hit and item.name.strip():
            hit = markets.resolve(snap, item.name, country)
        # A quote in another currency than the holding's is a different line (a cross-listing): not used.
        if hit and item.currency and hit["currency"] != item.currency.upper():
            return None
        return hit and {k: hit.get(k) for k in ("exchange", "exchange_name", "symbol", "name", "price", "currency",
                                                  "chg_1d", "date", "stale", "age_days")}
    results = await run_in_threadpool(lambda: [one(i) for i in body.items])
    fx = snap.get("fx") or {}
    return {"results": results, "fx": {"usd_rates": {**(fx.get("rates") or {}), "USD": 1.0}, "as_of": fx.get("as_of")}}


_directory_cache: dict[str, tuple[float, list]] = {}


def _directory() -> list[dict]:
    from src.engines import company_directory
    hit = _directory_cache.get("rows")
    if hit and time.monotonic() - hit[0] < _MARKETS_TTL:
        return hit[1]
    rows = company_directory.directory(_market_snapshot(), deals(), events=events())
    _directory_cache["rows"] = (time.monotonic(), rows)
    return rows


@router.get("/api/companies/directory")
async def companies_directory(
    q: Optional[str] = Query(None, max_length=80), kind: Literal["all", "listed", "private"] = "all",
    country: Optional[str] = Query(None, max_length=60), sector: Optional[str] = Query(None, max_length=60),
    sort: Literal["recent", "raised", "size", "deals", "name"] = "recent",
    limit: int = Query(50, ge=1, le=200), offset: int = Query(0, ge=0, le=100000),
    stage: Optional[str] = Query(None, max_length=40), investor: Optional[str] = Query(None, max_length=80),
    min_raised: Optional[float] = Query(None, ge=0), max_raised: Optional[float] = Query(None, ge=0),
    since: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> dict:
    """Every company on record: listed shares on 17 exchanges and private companies from the deals database.
    Private companies can also be filtered by last round (`stage`), backer (`investor`), dollars raised
    (`min_raised`, `max_raised`) and latest transaction (`since`)."""
    from src.engines import company_directory
    code = _country_or_404(country).iso2 if country else None
    rows = await run_in_threadpool(_directory)
    return company_directory.query(rows, q=q, kind=kind, country=code, sector=sector, sort=sort, limit=limit,
                                   offset=offset, stage=stage, investor=investor, min_raised=min_raised,
                                   max_raised=max_raised, since=since)


@router.get("/api/companies/directory/export")
async def companies_directory_export(
    q: Optional[str] = Query(None, max_length=80), country: Optional[str] = Query(None, max_length=60),
    sector: Optional[str] = Query(None, max_length=60),
    sort: Literal["recent", "raised", "size", "deals", "name"] = "recent",
    stage: Optional[str] = Query(None, max_length=40), investor: Optional[str] = Query(None, max_length=80),
    min_raised: Optional[float] = Query(None, ge=0), max_raised: Optional[float] = Query(None, ge=0),
    since: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$"),
) -> Response:
    """The private companies a search matches, as a CSV file of up to 2,000 rows."""
    from src.engines import company_directory
    code = _country_or_404(country).iso2 if country else None
    rows = await run_in_threadpool(_directory)
    found = company_directory.query([r for r in rows if r.get("kind") == "private"], q=q, kind="private", country=code,
                                    sector=sector, sort=sort, limit=2000, offset=0, stage=stage, investor=investor,
                                    min_raised=min_raised, max_raised=max_raised, since=since)
    # query() hides the full backer list from API rows; the export names every backer.
    full = {r["key"]: r for r in rows if r.get("kind") == "private"}
    body = company_directory.to_csv([full.get(r.get("key"), r) for r in found["rows"]])
    return Response(content=body, media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="african-private-companies.csv"',
                             "Cache-Control": "public, max-age=300"})


# ── Price history ─────────────────────────────────────────────────────────────

_history_cache: dict[tuple, tuple[float, dict]] = {}
_HISTORY_TTL = 1800
_SYMBOL_RE = re.compile(r"^[A-Za-z0-9 ._&/-]{1,60}$")
HISTORY_NOTE = ("Daily closes, adjusted for splits as the source reports them. Since 28 October 2026 from the daily "
                "snapshots kept for every exchange; before that from a backfill going back to 2010 where a source has "
                "it (Johannesburg and Cairo from Yahoo Finance; NGX from the exchange's own daily price lists, from "
                "July 2014, official closes as published; BRVM and the other markets from sikafinance, mostly from "
                "2016 to 2024) and an older daily-close archive for NGX and NSE Kenya. One row per trading day on "
                "which the share has a price; a day without a trade is not repeated. Dollar closes use that day's "
                "stored exchange rate and are empty for days before the rates were kept (28 October 2026).")


def _rate_on(fx: list[tuple[str, float]], day: str) -> Optional[float]:
    """The latest stored dollar rate on or before a day (local currency per dollar), or None."""
    best = None
    for d, rate in fx:
        if d > day:
            break
        best = rate
    return best


def _pct(a: Optional[float], b: Optional[float]) -> Optional[float]:
    return round(b / a - 1, 6) if a and b else None


def market_history_data(exchange: str, symbol: str, since: Optional[str] = None, until: Optional[str] = None) -> dict:
    """Daily closes for one listing, in local currency and in dollars, oldest first, with the change over the
    period. Raises 404 for an unknown exchange or a listing with no stored prices."""
    from src.engines import markets
    ex = markets.EXCHANGES.get((exchange or "").lower())
    if not ex:
        raise HTTPException(404, f"Unknown exchange '{exchange}'. Use one of: {', '.join(sorted(markets.EXCHANGES))}.")
    symbol = (symbol or "").strip()
    if not _SYMBOL_RE.match(symbol):
        raise HTTPException(422, "symbol must be a listing's ticker, as the screener or search returns it.")
    for label, value in (("since", since), ("until", until)):
        if value:
            try:
                date.fromisoformat(value)
            except ValueError:
                raise HTTPException(422, f"{label} must be a date as YYYY-MM-DD.")
    if since and until and since > until:
        raise HTTPException(422, "since must be on or before until.")
    key = (ex.key, symbol.upper(), since or "", until or "")
    hit = _history_cache.get(key)
    if hit and time.monotonic() - hit[0] < _HISTORY_TTL:
        return hit[1]
    if not _configured():
        raise HTTPException(503, "Price history is not available here.")
    r = _rpc_sync("market_history", {"p_exchange": ex.key, "p_symbol": symbol, "p_currency": ex.currency,
                                     "p_since": since})
    if r.status_code == 404:
        raise HTTPException(503, "Price history is being switched on. Try again shortly.")
    if r.status_code != 200:
        log.error("market_history failed: %s %s", r.status_code, r.text[:300])
        raise HTTPException(503, "Price history is temporarily unavailable.")
    body = r.json() or {}
    fx = sorted((d, float(v)) for d, v in (body.get("fx") or {}).items() if v)
    rows = []
    for p in body.get("prices") or []:
        day = str(p.get("date"))[:10]
        if until and day > until:
            continue
        close = float(p["close"]) if p.get("close") is not None else None
        rate = 1.0 if ex.currency == "USD" else _rate_on(fx, day)
        rows.append({"date": day, "close": close,
                     "close_usd": round(close / rate, 6) if close and rate else None,
                     "chg_1d": p.get("chg_1d"), "volume": p.get("volume"), "value_traded": p.get("value_traded"),
                     "mcap": p.get("mcap"), "source": p.get("source")})
    if not rows:
        raise HTTPException(404, "No stored prices for that listing in the period. Check the symbol with "
                                 "/markets/search, or widen the dates.")
    name = None
    try:
        latest = markets.quote(_market_snapshot(), ex.key, symbol)
        name = latest and latest.get("name")
    except HTTPException:
        pass
    first, last = rows[0], rows[-1]
    out = {"exchange": ex.key, "exchange_name": ex.name, "symbol": symbol.upper(), "name": name,
           "currency": ex.currency, "from": first["date"], "to": last["date"], "days": len(rows),
           "change": _pct(first["close"], last["close"]),
           "change_usd": _pct(next((x["close_usd"] for x in rows if x["close_usd"]), None), last["close_usd"]),
           "prices": rows, "note": HISTORY_NOTE}
    _history_cache[key] = (time.monotonic(), out)
    if len(_history_cache) > 2000:
        _history_cache.clear()
    return out


@router.get("/api/markets/history")
async def markets_history(exchange: str = Query(..., max_length=8), symbol: str = Query(..., max_length=60),
                          since: Optional[str] = Query(None, max_length=10),
                          until: Optional[str] = Query(None, max_length=10)) -> dict:
    return await run_in_threadpool(market_history_data, exchange, symbol, since, until)


@router.get("/api/markets/quote")
async def markets_quote(exchange: str = Query(..., max_length=8), symbol: str = Query(..., max_length=20)) -> dict:
    from src.engines import markets
    hit = markets.quote(await run_in_threadpool(_market_snapshot), exchange.lower(), symbol)
    if not hit:
        raise HTTPException(404, "No quote for that listing in the latest snapshot.")
    return hit
