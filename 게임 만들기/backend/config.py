from pathlib import Path
import os

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("CHARACTER_STUDIO_DATA", ROOT / "data"))
DB_PATH = DATA_DIR / "studio.db"
MEDIA_DIR = DATA_DIR / "media"
STATIC_DIR = ROOT / "backend" / "static"
TOKEN_FILE = DATA_DIR / ".replicate-token"

