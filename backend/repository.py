from __future__ import annotations

from datetime import datetime, timezone
from typing import Iterable
from uuid import uuid4

from .database import SearchDatabase


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class SearchRepository:
    def __init__(self, database: SearchDatabase) -> None:
        self.database = database

    def ensure_user(self, user_id: str, preferred_language: str = "en") -> None:
        now = utc_now_iso()
        with self.database.connect() as connection:
            existing = connection.execute("SELECT id FROM users WHERE id = ?", (user_id,)).fetchone()
            if existing:
                connection.execute(
                    "UPDATE users SET last_active_at = ?, preferred_language = COALESCE(preferred_language, ?) WHERE id = ?",
                    (now, preferred_language, user_id),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO users (id, preferred_language, created_at, last_active_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (user_id, preferred_language, now, now),
                )
                connection.execute(
                    """
                    INSERT INTO user_preferences (
                        user_id, frequency_weight, recency_weight, click_weight, personalization_weight
                    ) VALUES (?, 1.4, 2.0, 8.0, 3.0)
                    """,
                    (user_id,),
                )

    def ensure_session(self, user_id: str, session_id: str | None = None) -> str:
        self.ensure_user(user_id)
        now = utc_now_iso()
        resolved = session_id or f"session-{uuid4().hex[:12]}"
        with self.database.connect() as connection:
            existing = connection.execute("SELECT id FROM search_sessions WHERE id = ?", (resolved,)).fetchone()
            if existing:
                connection.execute(
                    "UPDATE search_sessions SET last_seen_at = ? WHERE id = ?",
                    (now, resolved),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO search_sessions (id, user_id, started_at, last_seen_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (resolved, user_id, now, now),
                )
        return resolved

    def fetch_words(self) -> list:
        with self.database.connect() as connection:
            return connection.execute("SELECT text, frequency FROM words ORDER BY text ASC").fetchall()

    def fetch_word(self, text: str):
        with self.database.connect() as connection:
            return connection.execute(
                """
                SELECT text, frequency, recent_boost, click_count, search_count
                FROM words WHERE text = ?
                """,
                (text,),
            ).fetchone()

    def upsert_word(self, text: str, frequency: int) -> None:
        now = utc_now_iso()
        with self.database.connect() as connection:
            existing = connection.execute("SELECT id FROM words WHERE text = ?", (text,)).fetchone()
            if existing:
                connection.execute(
                    "UPDATE words SET frequency = frequency + ?, updated_at = ? WHERE text = ?",
                    (frequency, now, text),
                )
            else:
                connection.execute(
                    """
                    INSERT INTO words (
                        text, frequency, recent_boost, click_count, search_count, created_at, updated_at
                    ) VALUES (?, ?, 0, 0, 0, ?, ?)
                    """,
                    (text, frequency, now, now),
                )

    def fetch_words_by_texts(self, texts: Iterable[str]) -> list:
        items = list(texts)
        if not items:
            return []

        placeholders = ",".join("?" for _ in items)
        with self.database.connect() as connection:
            return connection.execute(
                f"""
                SELECT text, frequency, recent_boost, click_count, search_count
                FROM words
                WHERE text IN ({placeholders})
                """,
                tuple(items),
            ).fetchall()

    def fetch_personalization(self, user_id: str) -> dict[str, int]:
        with self.database.connect() as connection:
            rows = connection.execute(
                """
                SELECT selected_text, COUNT(*) AS total
                FROM user_history
                WHERE user_id = ? AND selected_text IS NOT NULL
                GROUP BY selected_text
                """,
                (user_id,),
            ).fetchall()
        return {row["selected_text"]: row["total"] for row in rows}

    def fetch_user_weights(self, user_id: str) -> dict[str, float]:
        self.ensure_user(user_id)
        with self.database.connect() as connection:
            row = connection.execute(
                """
                SELECT frequency_weight, recency_weight, click_weight, personalization_weight
                FROM user_preferences
                WHERE user_id = ?
                """,
                (user_id,),
            ).fetchone()
        return {
            "frequency": row["frequency_weight"],
            "recency": row["recency_weight"],
            "click": row["click_weight"],
            "personalization": row["personalization_weight"],
        }

    def record_search(self, user_id: str, session_id: str, query: str) -> None:
        now = utc_now_iso()
        day = now[:10]
        self.ensure_session(user_id, session_id)
        with self.database.connect() as connection:
            connection.execute(
                "INSERT INTO search_events (user_id, session_id, query, created_at) VALUES (?, ?, ?, ?)",
                (user_id, session_id, query, now),
            )
            connection.execute(
                "INSERT INTO user_history (user_id, query, selected_text, created_at) VALUES (?, ?, NULL, ?)",
                (user_id, query, now),
            )
            connection.execute(
                """
                UPDATE words
                SET search_count = search_count + 1,
                    recent_boost = CASE WHEN text = ? THEN recent_boost + 1 ELSE recent_boost END,
                    updated_at = CASE WHEN text = ? THEN ? ELSE updated_at END
                WHERE text = ?
                """,
                (query, query, now, query),
            )
            connection.execute(
                """
                INSERT INTO analytics_daily (day, total_searches, total_clicks, unique_users, updated_at)
                VALUES (?, 1, 0, 1, ?)
                ON CONFLICT(day) DO UPDATE SET
                    total_searches = total_searches + 1,
                    unique_users = (
                        SELECT COUNT(DISTINCT user_id)
                        FROM search_events
                        WHERE substr(created_at, 1, 10) = excluded.day
                    ),
                    updated_at = excluded.updated_at
                """,
                (day, now),
            )

    def record_click(self, user_id: str, session_id: str, text: str) -> None:
        now = utc_now_iso()
        day = now[:10]
        self.ensure_session(user_id, session_id)
        with self.database.connect() as connection:
            row = connection.execute("SELECT id FROM words WHERE text = ?", (text,)).fetchone()
            if not row:
                raise LookupError("Suggestion not found.")
            connection.execute(
                """
                UPDATE words
                SET click_count = click_count + 1,
                    search_count = search_count + 1,
                    recent_boost = recent_boost + 2,
                    updated_at = ?
                WHERE text = ?
                """,
                (now, text),
            )
            connection.execute(
                "INSERT INTO click_events (user_id, session_id, word, created_at) VALUES (?, ?, ?, ?)",
                (user_id, session_id, text, now),
            )
            connection.execute(
                "INSERT INTO user_history (user_id, query, selected_text, created_at) VALUES (?, ?, ?, ?)",
                (user_id, text, text, now),
            )
            connection.execute(
                """
                INSERT INTO analytics_daily (day, total_searches, total_clicks, unique_users, updated_at)
                VALUES (?, 0, 1, 1, ?)
                ON CONFLICT(day) DO UPDATE SET
                    total_clicks = total_clicks + 1,
                    unique_users = (
                        SELECT COUNT(DISTINCT user_id)
                        FROM search_events
                        WHERE substr(created_at, 1, 10) = excluded.day
                    ),
                    updated_at = excluded.updated_at
                """,
                (day, now),
            )

    def fetch_trending(self, limit: int) -> list:
        with self.database.connect() as connection:
            return connection.execute(
                """
                SELECT query, COUNT(*) AS total
                FROM search_events
                GROUP BY query
                ORDER BY total DESC, MAX(created_at) DESC, query ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def fetch_top_words(self, limit: int) -> list:
        with self.database.connect() as connection:
            return connection.execute(
                """
                SELECT text, frequency, recent_boost, click_count, search_count
                FROM words
                ORDER BY frequency DESC, text ASC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def fetch_recent_activity(self, limit: int) -> list:
        with self.database.connect() as connection:
            return connection.execute(
                """
                SELECT user_id, query, selected_text, created_at
                FROM user_history
                ORDER BY created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

    def fetch_global_analytics(self) -> dict:
        with self.database.connect() as connection:
            total_searches = connection.execute("SELECT COUNT(*) AS total FROM search_events").fetchone()["total"]
            total_clicks = connection.execute("SELECT COUNT(*) AS total FROM click_events").fetchone()["total"]
            active_users = connection.execute("SELECT COUNT(DISTINCT id) AS total FROM users").fetchone()["total"]
            most_searched = connection.execute(
                """
                SELECT query, COUNT(*) AS total
                FROM search_events
                GROUP BY query
                ORDER BY total DESC, query ASC
                LIMIT 1
                """
            ).fetchone()
            daily = connection.execute(
                """
                SELECT day, total_searches, total_clicks, unique_users
                FROM analytics_daily
                ORDER BY day DESC
                LIMIT 7
                """
            ).fetchall()
        return {
            "totalSearches": total_searches,
            "totalClicks": total_clicks,
            "activeUsers": active_users,
            "mostSearched": {
                "query": most_searched["query"] if most_searched else "",
                "count": most_searched["total"] if most_searched else 0,
            },
            "daily": [
                {
                    "day": row["day"],
                    "totalSearches": row["total_searches"],
                    "totalClicks": row["total_clicks"],
                    "uniqueUsers": row["unique_users"],
                }
                for row in daily
            ],
        }

    def fetch_user_summary(self, user_id: str) -> dict:
        self.ensure_user(user_id)
        with self.database.connect() as connection:
            searches = connection.execute(
                "SELECT COUNT(*) AS total FROM search_events WHERE user_id = ?",
                (user_id,),
            ).fetchone()["total"]
            clicks = connection.execute(
                "SELECT COUNT(*) AS total FROM click_events WHERE user_id = ?",
                (user_id,),
            ).fetchone()["total"]
            favorites = connection.execute(
                """
                SELECT selected_text, COUNT(*) AS total
                FROM user_history
                WHERE user_id = ? AND selected_text IS NOT NULL
                GROUP BY selected_text
                ORDER BY total DESC, selected_text ASC
                LIMIT 5
                """,
                (user_id,),
            ).fetchall()
        return {
            "userId": user_id,
            "searches": searches,
            "clicks": clicks,
            "favoriteSelections": [
                {"text": row["selected_text"], "count": row["total"]}
                for row in favorites
            ],
        }
