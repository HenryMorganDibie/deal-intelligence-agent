"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
import os
from pathlib import Path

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
    import threading
    import anyio.to_thread
    import fastapi.concurrency

    # Cloudflare's Pyodide runtime is single-threaded. The threading module
    # imports, but creating native locks/semaphores is unsupported and can trap
    # the isolate. The API's lock-protected sections are synchronous and never
    # yield, so an inline context manager preserves their single-isolate safety.
    class _InlineLock:
        def __init__(self, value=1):
            self.value = value

        def acquire(self, blocking=True, timeout=-1):
            return True

        def release(self, n=1):
            return None

        def locked(self):
            return False

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

    class _InlineLocal:
        pass

    threading.Lock = _InlineLock
    threading.RLock = _InlineLock
    threading.Semaphore = _InlineLock
    threading.BoundedSemaphore = _InlineLock
    threading.local = _InlineLocal
    threading.get_ident = lambda: 0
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


class Default(WorkerEntrypoint):
    async def fetch(self, request):
        try:
            _apply_worker_environment(self.env)
            from urllib.parse import urlparse
            path = urlparse(request.url).path
            if path == "/__worker_probe":
                return Response.json({"worker": True, "python": True})
            if path == "/__import_probe":
                app = _load_app()
                return Response.json({"imported": True, "routes": len(app.routes)})
            if path == "/__module_probe":
                from importlib import import_module
                from urllib.parse import parse_qs
                module = (parse_qs(urlparse(request.url).query).get("name") or [""])[0]
                allowed = {
                    "src.request_identity", "src.agents.signal_agent", "src.hosted_market",
                    "src.election_feed", "src.election_alerts", "src.contact",
                    "src.election_live", "src.election_polls", "src.public_api", "src.billing",
                    "api.index",
                }
                if module not in allowed:
                    return Response.json({"error": "module_not_allowed"}, status=400)
                try:
                    import_module(module)
                    return Response.json({"module": module, "imported": True})
                except BaseException as exc:
                    return Response.json({"module": module, "imported": False,
                                          "error": type(exc).__name__, "detail": str(exc)[:400]})
            app = _load_app()
            return await asgi.fetch(app, request.js_object, self.env)
        except Exception as exc:
            # Keep preview diagnostics actionable without returning environment
            # values, headers, or credentials to the caller.
            return Response.json(
                {"error": type(exc).__name__, "detail": str(exc)[:500]},
                status=500,
            )
