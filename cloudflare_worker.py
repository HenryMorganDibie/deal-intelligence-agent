"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
import gzip
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "python_modules" / "src" / "data"
os.environ.setdefault("DEAL_INTEL_STATIC_DATA_DIR", str(DATA_DIR))

_REFERENCE_CACHE = Path("/tmp/deal-intel-reference-data")
_REFERENCE_CACHE.mkdir(parents=True, exist_ok=True)
_APP = None

_ENV_NAMES = (
    "SUPABASE_URL",
    "SUPABASE_PUBLISHABLE_KEY",
    "DEAL_INTEL_API_SECRET",
    "DEAL_INTEL_WEB_SECRET",
    "DEAL_INTEL_APP_URL",
    "NEXT_PUBLIC_SITE_URL",
    "GROQ_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENCODE_API_KEY",
    "OLLAMA_API_KEY",
    "OPENROUTER_API_KEY",
    "GEMINI_API_KEY",
    "SENDBYTE_API_KEY",
    "TAVILY_API_KEY",
    "CRON_SECRET",
    "DEAL_INTEL_ADMIN_KEY",
)


def _apply_worker_environment(env):
    # Cloudflare exposes runtime vars and secrets through WorkerEntrypoint.env.
    # The existing FastAPI application reads configuration from os.environ at
    # import time, so copy only explicitly named bindings before importing it.
    for name in _ENV_NAMES:
        try:
            value = getattr(env, name)
        except AttributeError:
            continue
        if value is not None:
            os.environ[name] = str(value)


def _inflate_reference(filename: str):
    compressed = DATA_DIR / f"{filename}.gz"
    if not compressed.exists():
        return None
    target = _REFERENCE_CACHE / filename
    if not target.exists():
        with gzip.open(compressed, "rb") as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)
    return target


def _load_app():
    global _APP
    if _APP is not None:
        return _APP

    # Python Workers do not provide OS threads. FastAPI/Starlette normally use
    # AnyIO's thread pool for synchronous helpers, so run those helpers inline
    # in the request task. This is safe for the Worker event loop because the
    # adapter is single-threaded; asynchronous network work remains awaitable.
    async def _run_inline(func, *args, **kwargs):
        return func(*args, **kwargs)

    import fastapi.concurrency
    import fastapi.routing
    import starlette.concurrency
    import starlette.routing

    fastapi.concurrency.run_in_threadpool = _run_inline
    fastapi.routing.run_in_threadpool = _run_inline
    starlette.concurrency.run_in_threadpool = _run_inline
    starlette.routing.run_in_threadpool = _run_inline

    # Import modules before api.index so their paths can be redirected before
    # any request handler reads the compressed reference snapshots.
    from src.engines import dfi_disclosures, measured, merger_filings
    from src import ng_candidates

    for module, attribute, filename in (
        (dfi_disclosures, "SNAPSHOT_PATH", "dfi_disclosures.json"),
        (measured, "TABLES_PATH", "measured_outcomes.json"),
        (merger_filings, "FILINGS_PATH", "merger_filings.json"),
        (ng_candidates, "PATH", "ng_candidates_2027.json"),
    ):
        expanded = _inflate_reference(filename)
        if expanded is not None:
            setattr(module, attribute, expanded)

    from api.index import app
    _APP = app
    return _APP


from workers import WorkerEntrypoint, asgi


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        _apply_worker_environment(self.env)
        app = _load_app()
        return await asgi.fetch(app, request.js_object, self.env)
