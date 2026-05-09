import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_DIR = BASE_DIR / "database"
DATABASE_PATH = Path(os.environ.get("SEARCH_ENGINE_DB_PATH", DATABASE_DIR / "search_engine_local.db"))
SCHEMA_PATH = DATABASE_DIR / "schema.sql"
SEED_SOURCE_PATH = BASE_DIR / "data.txt"

DEFAULT_TOP_K = 5
MAX_HISTORY_ITEMS = 10
