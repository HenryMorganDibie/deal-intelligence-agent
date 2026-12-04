"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
from pathlib import Path
import shutil

# PyWrangler vendors Python dependencies under python_modules. The app also
# reads JSON/JSONL source data next to its modules, so copy those bundled files
# into the Worker isolate's ephemeral filesystem before importing FastAPI.
ROOT = Path(__file__).resolve().parent
BUNDLED_DATA = ROOT / "python_modules" / "src" / "data"
RUNTIME_DATA = ROOT / "src" / "data"
if BUNDLED_DATA.is_dir():
    RUNTIME_DATA.mkdir(parents=True, exist_ok=True)
    shutil.copytree(BUNDLED_DATA, RUNTIME_DATA, dirs_exist_ok=True)

from workers import asgi
from api.index import app

Default = asgi.entrypoint(app)
