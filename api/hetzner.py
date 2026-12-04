"""Combined ASGI application for the Hetzner deployment.

Vercel exposes these FastAPI apps as separate function entry points. On a
persistent ASGI host they can share one process while retaining their original
route paths and handlers.
"""
from api.index import app
from api.market_snapshot import app as market_snapshot_app
from api.visible_page import app as visible_page_app

app.include_router(market_snapshot_app.router)
app.include_router(visible_page_app.router)
