"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
from workers import asgi

from api.index import app

Default = asgi.entrypoint(app)
