from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import os
import sqlite3

from wordfreq import top_n_list

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SEARCH_ENGINE_DB_PATH", ROOT_DIR / "database" / "search_engine_local.db"))
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"

DEFAULT_LANGUAGE = os.environ.get("WORDFREQ_LANGUAGE", "en")
DEFAULT_LIMIT = int(os.environ.get("WORDFREQ_LIMIT", "50000"))


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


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


def build_wordfreq_dataset(language: str, limit: int) -> list[tuple[str, int]]:
    raw_words = top_n_list(language, limit)
    items: list[tuple[str, int]] = []
    seen: set[str] = set()

    # Convert ranking into a simple descending frequency score.
    for index, word in enumerate(raw_words):
        normalized = normalize_text(word)
        if not normalized or normalized in seen:
            continue
        if len(normalized) > 60:
            continue
        seen.add(normalized)
        frequency = max(1, limit - index)
        items.append((normalized, frequency))

    return items


def main() -> None:
    language = DEFAULT_LANGUAGE
    limit = DEFAULT_LIMIT
    rows = build_wordfreq_dataset(language, limit)
    now = utc_now_iso()

    connection = sqlite3.connect(DB_PATH)
    try:
        connection.execute("PRAGMA journal_mode=MEMORY;")
        connection.execute("PRAGMA synchronous=NORMAL;")
        connection.execute("PRAGMA temp_store=MEMORY;")
        reset_database(connection)
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        connection.executemany(
            """
            INSERT INTO words (
                text, frequency, recent_boost, click_count, search_count, created_at, updated_at
            ) VALUES (?, ?, 0, 0, 0, ?, ?)
            """,
            [(text, frequency, now, now) for text, frequency in rows],
        )
        connection.executemany(
            """
            INSERT INTO users (id, preferred_language, created_at, last_active_at)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("student-demo", language, now, now),
                ("guest", language, now, now),
                ("unicode-demo", "hi", now, now),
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
                ("unicode-demo", 1.2, 2.4, 8.0, 3.4),
            ],
        )
        connection.commit()
        print(f"Imported {len(rows)} wordfreq entries for '{language}' into {DB_PATH}.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
