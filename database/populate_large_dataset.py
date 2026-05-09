from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
import os
import sqlite3

ROOT_DIR = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SEARCH_ENGINE_DB_PATH", ROOT_DIR / "database" / "search_engine_local.db"))
SCHEMA_PATH = ROOT_DIR / "database" / "schema.sql"
SOURCE_PATH = ROOT_DIR / "data.txt"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def normalize_text(text: str) -> str:
    return " ".join(text.strip().lower().split())


def build_dataset() -> list[tuple[str, int]]:
    items: dict[str, int] = {}

    for line in SOURCE_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        text, frequency = line.split("\t", maxsplit=1)
        items[normalize_text(text)] = int(frequency)

    themed_groups = {
        "ai": ["artificial intelligence", "ai tools", "ai tutorial", "ai search engine"],
        "dsa": ["dynamic programming", "disjoint set union", "binary search tree", "graph traversal"],
        "web": ["react hooks", "flask api", "rest api design", "frontend deployment"],
        "db": ["sqlite indexing", "database normalization", "mongo aggregation", "query optimization"],
        "ml": ["machine learning basics", "model ranking", "click through rate", "recommendation engine"],
        "unicode": ["नमस्ते दुनिया", "डेटा स्ट्रक्चर", "árbol binario", "bonjour recherche", "hola busqueda"],
    }

    base_score = 4
    for group_index, phrases in enumerate(themed_groups.values(), start=1):
        for item_index, phrase in enumerate(phrases, start=1):
            items[normalize_text(phrase)] = base_score + group_index + item_index

    suffixes = ["guide", "tutorial", "practice", "examples", "project", "notes"]
    stems = [
        "search engine",
        "trie autocomplete",
        "system design",
        "data structures",
        "web development",
        "voice search",
        "analytics dashboard",
        "personalized ranking",
    ]

    score = 3
    for stem in stems:
        for suffix in suffixes:
            items[normalize_text(f"{stem} {suffix}")] = score
            score = 3 if score >= 12 else score + 1

    return sorted(items.items())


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
    rows = build_dataset()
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
                ("student-demo", "en", now, now),
                ("guest", "en", now, now),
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
        print(f"Loaded {len(rows)} phrases into {DB_PATH}.")
    finally:
        connection.close()


if __name__ == "__main__":
    main()
