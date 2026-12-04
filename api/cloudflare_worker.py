"""Cloudflare Python Worker entrypoint for the existing FastAPI application.

This is a branch-only compatibility probe. It does not deploy or change the
existing Vercel API configuration.
"""
from workers import asgi

from api.index import app

Default = asgi.entrypoint(app)
