from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Optional

from .config import DEFAULT_TOP_K
from .database import SearchDatabase
from .repository import SearchRepository

class TrieNode:
    def __init__(self) -> None:
        self.children: Dict[str, "TrieNode"] = {}
        self.is_end_of_word = False
        self.frequency = 0
        self.max_subtree_frequency = 0


class UnicodeTrie:
    def __init__(self) -> None:
        self.root = TrieNode()

    def insert(self, phrase: str, count: int = 1) -> None:
        if not phrase or count <= 0:
            return

        current = self.root
        current.max_subtree_frequency = max(current.max_subtree_frequency, count)
        for char in phrase:
            if char not in current.children:
                current.children[char] = TrieNode()
            current = current.children[char]
            current.max_subtree_frequency = max(current.max_subtree_frequency, current.frequency + count)

        current.is_end_of_word = True
        current.frequency += count
        current.max_subtree_frequency = max(current.max_subtree_frequency, current.frequency)

    def contains(self, phrase: str) -> bool:
        node = self._walk(phrase)
        return bool(node and node.is_end_of_word)

    def search_prefix(self, prefix: str) -> List[tuple[str, int]]:
        node = self._walk(prefix)
        if not node:
            return []

        results: List[tuple[str, int]] = []
        self._collect_words(node, prefix, results)
        return results

    def _walk(self, text: str) -> Optional[TrieNode]:
        if not text:
            return None

        current = self.root
        for char in text:
            if char not in current.children:
                return None
            current = current.children[char]
        return current

    def _collect_words(self, node: TrieNode, prefix: str, results: List[tuple[str, int]]) -> None:
        if node.is_end_of_word:
            results.append((prefix, node.frequency))

        ordered_children = sorted(
            node.children.items(),
            key=lambda item: (-item[1].max_subtree_frequency, item[0]),
        )
        for character, child in ordered_children:
            self._collect_words(child, prefix + character, results)


@dataclass
class Suggestion:
    text: str
    frequency: int
    recent_boost: int
    click_rate: float
    personalization_boost: int
    score: float
    fuzzy_match: bool
    edit_distance: int

    def to_dict(self) -> dict:
        return {
            "text": self.text,
            "frequency": self.frequency,
            "recentBoost": self.recent_boost,
            "clickRate": round(self.click_rate, 3),
            "personalizationBoost": self.personalization_boost,
            "score": round(self.score, 3),
            "fuzzyMatch": self.fuzzy_match,
            "editDistance": self.edit_distance,
        }


class SearchEngineService:
    def __init__(self, database: SearchDatabase) -> None:
        self.database = database
        self.repository = SearchRepository(database)
        self.trie = UnicodeTrie()
        self.refresh_trie()

    @staticmethod
    def normalize_text(text: str) -> str:
        return " ".join(text.strip().lower().split())

    @staticmethod
    def compute_edit_distance(left: str, right: str) -> int:
        if left == right:
            return 0

        previous = list(range(len(right) + 1))
        current = [0] * (len(right) + 1)
        for i, left_char in enumerate(left, start=1):
            current[0] = i
            for j, right_char in enumerate(right, start=1):
                substitution_cost = 0 if left_char == right_char else 1
                current[j] = min(previous[j] + 1, current[j - 1] + 1, previous[j - 1] + substitution_cost)
            previous, current = current, previous
        return previous[-1]

    @staticmethod
    def should_use_fuzzy_search(query: str) -> bool:
        return len(query) >= 2

    @staticmethod
    def max_fuzzy_distance(query: str) -> int:
        if len(query) <= 4:
            return 1
        return 2

    def refresh_trie(self) -> None:
        self.trie = UnicodeTrie()
        rows = self.repository.fetch_words()
        for row in rows:
            self.trie.insert(row["text"], row["frequency"])

    def insert(self, text: str, frequency: int = 1, user_id: str = "guest") -> dict:
        normalized = self.normalize_text(text)
        if not normalized or frequency <= 0:
            raise ValueError("Text must be non-empty and frequency must be positive.")

        self.repository.ensure_user(user_id)
        self.repository.upsert_word(normalized, frequency)
        self.refresh_trie()
        return self.get_word(normalized)

    def get_word(self, text: str) -> dict:
        row = self.repository.fetch_word(text)

        if not row:
            raise LookupError("Word not found.")

        search_count = row["search_count"] or 0
        click_count = row["click_count"] or 0
        click_rate = click_count / search_count if search_count else 0.0
        return {
            "text": row["text"],
            "frequency": row["frequency"],
            "recentBoost": row["recent_boost"],
            "clickRate": round(click_rate, 3),
            "searchCount": search_count,
            "clickCount": click_count,
        }

    def search(
        self,
        query: str,
        user_id: str = "guest",
        session_id: str | None = None,
        enable_fuzzy: bool = False,
        limit: int = DEFAULT_TOP_K,
    ) -> dict:
        normalized = self.normalize_text(query)
        resolved_session = self.repository.ensure_session(user_id, session_id)
        if not normalized:
            return {
                "query": query,
                "normalizedQuery": normalized,
                "userId": user_id,
                "sessionId": resolved_session,
                "suggestions": [],
                "usedFuzzyFallback": False,
            }

        self.repository.record_search(user_id, resolved_session, normalized)
        prefix_matches = self.trie.search_prefix(normalized)
        used_fuzzy = False

        if prefix_matches:
            candidate_texts = [text for text, _ in prefix_matches]
            edit_distances = {text: 0 for text in candidate_texts}
        elif enable_fuzzy:
            fuzzy_matches = self._fuzzy_candidates(normalized)
            if fuzzy_matches:
                used_fuzzy = True
                candidate_texts = [item["text"] for item in fuzzy_matches]
                edit_distances = {item["text"]: item["edit_distance"] for item in fuzzy_matches}
            else:
                candidate_texts = []
                edit_distances = {}
        else:
            candidate_texts = []
            edit_distances = {}

        suggestions = self._build_ranked_suggestions(
            candidate_texts=candidate_texts,
            user_id=user_id,
            limit=limit,
            used_fuzzy=used_fuzzy,
            edit_distances=edit_distances,
        )

        return {
            "query": query,
            "normalizedQuery": normalized,
            "userId": user_id,
            "sessionId": resolved_session,
            "usedFuzzyFallback": used_fuzzy,
            "suggestions": [suggestion.to_dict() for suggestion in suggestions],
        }

    def track_click(self, text: str, user_id: str = "guest", session_id: str | None = None) -> dict:
        normalized = self.normalize_text(text)
        if not normalized:
            raise ValueError("Suggestion text is required.")

        resolved_session = self.repository.ensure_session(user_id, session_id)
        self.repository.record_click(user_id, resolved_session, normalized)
        return self.get_word(normalized)

    def get_trending(self, limit: int = 10) -> list[dict]:
        rows = self.repository.fetch_trending(limit)
        return [{"query": row["query"], "count": row["total"]} for row in rows]

    def get_analytics(self, limit: int = 5, user_id: str | None = None) -> dict:
        global_summary = self.repository.fetch_global_analytics()
        popular_words = self.repository.fetch_top_words(limit)
        recent_activity = self.repository.fetch_recent_activity(limit)
        payload = {
            **global_summary,
            "topWords": [
                {
                    "text": row["text"],
                    "frequency": row["frequency"],
                    "recentBoost": row["recent_boost"],
                    "clickCount": row["click_count"],
                    "searchCount": row["search_count"],
                }
                for row in popular_words
            ],
            "recentActivity": [
                {
                    "userId": row["user_id"],
                    "query": row["query"],
                    "selectedText": row["selected_text"],
                    "createdAt": row["created_at"],
                }
                for row in recent_activity
            ],
            "trending": self.get_trending(limit),
        }
        if user_id:
            payload["userSummary"] = self.repository.fetch_user_summary(user_id)
        return payload

    def _fuzzy_candidates(self, query: str) -> list[dict]:
        if not self.should_use_fuzzy_search(query):
            return []

        with self.database.connect() as connection:
            rows = connection.execute("SELECT text FROM words ORDER BY frequency DESC, text ASC").fetchall()

        candidates = []
        max_distance = self.max_fuzzy_distance(query)
        for row in rows:
            text = row["text"]
            distance = self.compute_edit_distance(query, text)
            if distance <= max_distance:
                candidates.append({"text": text, "edit_distance": distance})
        return candidates

    def _build_ranked_suggestions(
        self,
        candidate_texts: List[str],
        user_id: str,
        limit: int,
        used_fuzzy: bool,
        edit_distances: dict[str, int],
    ) -> List[Suggestion]:
        if not candidate_texts:
            return []

        word_rows = self.repository.fetch_words_by_texts(candidate_texts)
        personalization_map = self.repository.fetch_personalization(user_id)
        weights = self.repository.fetch_user_weights(user_id)
        suggestions: List[Suggestion] = []
        for row in word_rows:
            search_count = row["search_count"] or 0
            click_count = row["click_count"] or 0
            click_rate = click_count / search_count if search_count else 0.0
            personalization_boost = personalization_map.get(row["text"], 0)

            score = (
                weights["frequency"] * row["frequency"]
                + weights["recency"] * row["recent_boost"]
                + weights["click"] * click_rate
                + weights["personalization"] * personalization_boost
            )
            if used_fuzzy:
                score -= edit_distances.get(row["text"], 0) * 1.5

            suggestions.append(
                Suggestion(
                    text=row["text"],
                    frequency=row["frequency"],
                    recent_boost=row["recent_boost"],
                    click_rate=click_rate,
                    personalization_boost=personalization_boost,
                    score=score,
                    fuzzy_match=used_fuzzy,
                    edit_distance=edit_distances.get(row["text"], 0),
                )
            )

        suggestions.sort(key=lambda item: (-item.score, item.edit_distance, item.text))
        return suggestions[:limit]
