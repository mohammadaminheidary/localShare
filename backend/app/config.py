"""Application settings for the LocalShare server."""

from pathlib import Path
import os


PROJECT_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = PROJECT_ROOT / "frontend"
STORAGE_DIR = Path(os.environ.get("LOCALSHARE_STORAGE", PROJECT_ROOT / "storage")).expanduser()
DATABASE_PATH = Path(os.environ.get("LOCALSHARE_DATABASE", STORAGE_DIR / "localshare.sqlite3")).expanduser()
MAX_UPLOAD_BYTES = int(os.environ.get("LOCALSHARE_MAX_UPLOAD_BYTES", str(10 * 1024**3)))
CHUNK_SIZE = 1024 * 1024
PAIRING_TOKEN_TTL_SECONDS = 120
PAIRING_REQUEST_TTL_SECONDS = 300

