"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
import os
from pathlib import Path

os.environ["DEAL_INTEL_CLOUDFLARE_WORKER"] = "1"

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "python_modules" / "src" / "data"
os.environ.setdefault("DEAL_INTEL_STATIC_DATA_DIR", str(DATA_DIR))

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


def _load_app():
    global _APP
    if _APP is not None:
        return _APP

    # Python Workers do not provide OS threads. Execute synchronous helpers
    # inline and keep the asynchronous FastAPI request lifecycle intact.
    async def _run_inline(func, *args, **kwargs):
        return func(*args, **kwargs)

    class _InlineFuture:
        def __init__(self, func, args, kwargs):
            self._result = None
            self._exception = None
            try:
                self._result = func(*args, **kwargs)
            except BaseException as exc:
                self._exception = exc

        def result(self, timeout=None):
            if self._exception is not None:
                raise self._exception
            return self._result

        def exception(self, timeout=None):
            return self._exception

        def done(self):
            return True

        def cancelled(self):
            return False

        def cancel(self):
            return False

        def add_done_callback(self, callback):
            callback(self)

    class _InlineExecutor:
        def __init__(self, *args, **kwargs):
            pass

        def submit(self, func, *args, **kwargs):
            return _InlineFuture(func, args, kwargs)

        def map(self, func, *iterables, timeout=None, chunksize=1):
            return map(func, *iterables)

        def shutdown(self, wait=True, *, cancel_futures=False):
            return None

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            self.shutdown()
            return False

    import asyncio
    import concurrent.futures
    import anyio.to_thread
    import fastapi.concurrency
    import fastapi.routing
    import starlette.concurrency
    import starlette.routing

    fastapi.concurrency.run_in_threadpool = _run_inline
    fastapi.routing.run_in_threadpool = _run_inline
    starlette.concurrency.run_in_threadpool = _run_inline
    starlette.routing.run_in_threadpool = _run_inline

    # Several API engines use ThreadPoolExecutor for parallel source reads.
    # The inline executor preserves Future/result/map semantics; requests are
    # sequential in this single-threaded runtime rather than failing at startup.
    concurrent.futures.ThreadPoolExecutor = _InlineExecutor
    concurrent.futures.as_completed = lambda futures, timeout=None: iter(futures)
    concurrent.futures.wait = lambda futures, timeout=None, return_when=None: (set(futures), set())
    anyio.to_thread.run_sync = _run_inline
    asyncio.to_thread = _run_inline

    import fastapi.routing
    import starlette.concurrency
    import starlette.routing

    # Reference-data readers transparently fall back to sibling .json.gz files.
    from api.index import app
    _APP = app
    return _APP


from workers import WorkerEntrypoint, Response, asgi

# Load FastAPI lazily on the first request, after Worker bindings are copied
# into os.environ. The preview is gated to Workers Paid, whose 30-second
# request CPU budget covers module initialization without consuming the Worker's
# separate 1-second startup allowance.


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            _apply_worker_environment(self.env)
            app = _load_app()
            from api.index import configure_worker_runtime
            configure_worker_runtime()
            return await asgi.fetch(app, request.js_object, self.env)
        except Exception as exc:
            # Never return exception details or environment-derived values to callers.
            print(f"Deal Intelligence API Worker request failed: {type(exc).__name__}")
            return Response.json({"detail": "Internal server error."}, status=500)
