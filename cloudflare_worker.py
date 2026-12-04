"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
import os
from pathlib import Path

# Python Workers mount the source tree read-only. Keep bundled static data in
# python_modules and point data loaders there instead of copying into /session.
ROOT = Path(__file__).resolve().parent
os.environ.setdefault("DEAL_INTEL_STATIC_DATA_DIR", str(ROOT / "python_modules" / "src" / "data"))

from workers import asgi
from api.index import app

Default = asgi.entrypoint(app)
