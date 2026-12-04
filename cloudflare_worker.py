"""Branch-only Cloudflare Python Worker adapter for the existing FastAPI app."""
import gzip
import os
import shutil
from pathlib import Path

# Python Workers mount the source tree read-only. Static reference data is bundled
# under python_modules and the large snapshots are compressed for the Worker size
# limit, then expanded into the isolate's ephemeral filesystem at startup.
ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "python_modules" / "src" / "data"
os.environ.setdefault("DEAL_INTEL_STATIC_DATA_DIR", str(DATA_DIR))

_REFERENCE_CACHE = Path("/tmp/deal-intel-reference-data")
_REFERENCE_CACHE.mkdir(parents=True, exist_ok=True)


def _inflate_reference(filename: str):
    compressed = DATA_DIR / f"{filename}.gz"
    if not compressed.exists():
        return None
    target = _REFERENCE_CACHE / filename
    if not target.exists():
        with gzip.open(compressed, "rb") as source, target.open("wb") as output:
            shutil.copyfileobj(source, output)
    return target


# Import the modules before api.index so their paths can be redirected before
# any request handler reads the compressed reference snapshots.
from src.engines import dfi_disclosures, measured, merger_filings  # noqa: E402
from src import ng_candidates  # noqa: E402

for module, attribute, filename in (
    (dfi_disclosures, "SNAPSHOT_PATH", "dfi_disclosures.json"),
    (measured, "TABLES_PATH", "measured_outcomes.json"),
    (merger_filings, "FILINGS_PATH", "merger_filings.json"),
    (ng_candidates, "PATH", "ng_candidates_2027.json"),
):
    expanded = _inflate_reference(filename)
    if expanded is not None:
        setattr(module, attribute, expanded)

from workers import asgi  # noqa: E402
from api.index import app  # noqa: E402

Default = asgi.entrypoint(app)
