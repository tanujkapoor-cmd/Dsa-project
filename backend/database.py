from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Generator, Iterable

from .config import DATABASE_DIR, DATABASE_PATH, SCHEMA_PATH


class SearchDatabase:
    def __init__(self, db_path: Path = DATABASE_PATH, schema_path: Path = SCHEMA_PATH) -> None:
        self.db_path = Path(db_path)
        self.schema_path = Path(schema_path)

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        connection = sqlite3.connect(self.db_path)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA journal_mode=MEMORY;")
        connection.execute("PRAGMA synchronous=NORMAL;")
        connection.execute("PRAGMA temp_store=MEMORY;")
        try:
            yield connection
            connection.commit()
        finally:
            connection.close()

    def initialize(self) -> None:
        DATABASE_DIR.mkdir(parents=True, exist_ok=True)
        schema_sql = self.schema_path.read_text(encoding="utf-8")
        try:
            with self.connect() as connection:
                connection.executescript(schema_sql)
        except sqlite3.OperationalError:
            with self.connect() as connection:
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
                connection.executescript(schema_sql)

    def executemany(self, query: str, rows: Iterable[tuple]) -> None:
        with self.connect() as connection:
            connection.executemany(query, rows)
