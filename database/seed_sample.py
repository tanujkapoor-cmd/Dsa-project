from __future__ import annotations

import os
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SEARCH_ENGINE_DB_PATH", ROOT_DIR / "database" / "search_engine_local.db"))
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"
SOURCE_PATH = ROOT_DIR / "data.txt"


def normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def reset_database(connection: sqlite3.Connection) -> None:
    connection.executescript(
        """
        DROP TABLE IF EXISTS analytics_daily;
        DROP TABLE IF EXISTS user_history;
        DROP TABLE IF EXISTS click_events;
        DROP TABLE IF EXISTS search_events;
        DROP TABLE IF EXISTS search_sessions;
        DROP TABLE IF EXISTS user_preferences;
        DROP TABLE IF EXISTS users;
        DROP TABLE IF EXISTS words;
        """
    )


def main() -> None:
    connection = sqlite3.connect(DB_PATH)
    try:
        connection.execute("PRAGMA journal_mode=MEMORY;")
        connection.execute("PRAGMA synchronous=NORMAL;")
        connection.execute("PRAGMA temp_store=MEMORY;")
        reset_database(connection)
        schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
        connection.executescript(schema_sql)

        now = utc_now_iso()
        rows = []
        for line in SOURCE_PATH.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            text, frequency = line.split("\t", maxsplit=1)
            rows.append((normalize_text(text), int(frequency), now, now))

        connection.executemany(
            """
            INSERT INTO words (
                text, frequency, recent_boost, click_count, search_count, created_at, updated_at
            ) VALUES (?, ?, 0, 0, 0, ?, ?)
            """,
            rows,
        )
        connection.executemany(
            """
            INSERT INTO users (id, preferred_language, created_at, last_active_at)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("student-demo", "en", now, now),
                ("guest", "en", now, now),
            ],
        )
        connection.executemany(
            """
            INSERT INTO user_preferences (
                user_id, frequency_weight, recency_weight, click_weight, personalization_weight
            ) VALUES (?, ?, ?, ?, ?)
            """,
            [
                ("student-demo", 1.4, 2.0, 8.0, 3.0),
                ("guest", 1.4, 2.0, 8.0, 3.0),
            ],
        )
        connection.commit()
        print(f"Seeded {len(rows)} words into {DB_PATH}.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
