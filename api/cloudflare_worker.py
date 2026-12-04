"""Cloudflare Python Worker entrypoint for the existing FastAPI application.

This is a branch-only compatibility probe. It does not deploy or change the
existing Vercel API configuration. The existing FastAPI app remains the source
of route behavior; this wrapper only adapts its ASGI entrypoint.
"""
from workers import asgi

# PyWrangler attaches api/index.py as the top-level `index` module.
from index import app

Default = asgi.entrypoint(app)
