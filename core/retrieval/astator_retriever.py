"""Read-only Astator relationship channel for Azure Memory."""

from __future__ import annotations

import asyncio
import math
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from astrbot.api import logger

from .hybrid_retriever import HybridResult

_TOKEN_RE = re.compile(r"[0-9A-Za-z_\u4e00-\u9fff]+")


class AstatorRelationshipRetriever:
    """Read Astator's relationship events and shared memories.

    The current relationship state is already injected by Astator itself;
    this channel only contributes historical relationship moments.
    """

    def __init__(
        self,
        config: dict[str, Any],
        text_processor: Any | None = None,
        service_client: Any | None = None,
    ) -> None:
        self.config = config or {}
        self.text_processor = text_processor
        self.service_client = service_client
        self.use_service = bool(self.config.get("use_service", True))
        self.db_path = str(self.config.get("db_path") or "").strip()
        self.scope_key = str(self.config.get("scope_key") or "g").strip()
        self.max_items = max(1, min(10, int(self.config.get("max_items", 3) or 3)))
        self.max_age_days = max(1, int(self.config.get("max_age_days", 180) or 180))
        self.cache_ttl = max(0, int(self.config.get("cache_ttl_seconds", 60) or 0))
        self._state_cache: dict[tuple[str, str], tuple[float, dict[str, Any] | None]] = {}

    async def get_state(
        self, user_id: str, scope_key: str | None = None
    ) -> dict[str, Any] | None:
        """Return the current Astator state for one user, read-only.

        Args:
            user_id: Platform user id.
            scope_key: Astator scope key; defaults to configured value.

        Returns:
            A compact state dict, or None when unavailable.
        """
        scope = (scope_key or self.scope_key).strip()
        key = (scope, str(user_id))
        now = time.monotonic()
        cached = self._state_cache.get(key)
        if cached and now - cached[0] < self.cache_ttl:
            return cached[1]
        state = None
        if self.service_client is not None and self.use_service:
            state = await self.service_client.get_state(str(user_id), scope)
        if state is None and self.db_path and Path(self.db_path).is_file():
            try:
                state = await asyncio.to_thread(
                    self._read_state, scope, str(user_id)
                )
            except Exception as exc:
                logger.warning("Azure Memory 读取 Astator 状态失败：%s", exc)
                state = None
        self._state_cache[key] = (now, state)
        return state

    def _read_state(self, scope_key: str, user_id: str) -> dict[str, Any] | None:
        uri = f"file:{Path(self.db_path).as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=1.5)
        try:
            row = conn.execute(
                "SELECT id, stage, trust, intimacy, liking, respect, safety, "
                "tension, commitment, meta FROM relationships "
                "WHERE scope_key = ? AND user_id = ? ORDER BY id DESC LIMIT 1",
                (scope_key, user_id),
            ).fetchone()
            if not row:
                return None
            return {
                "relationship_id": int(row[0]),
                "stage": str(row[1] or ""),
                "trust": float(row[2] or 0),
                "intimacy": float(row[3] or 0),
                "liking": float(row[4] or 0),
                "respect": float(row[5] or 0),
                "safety": float(row[6] or 0),
                "tension": float(row[7] or 0),
                "commitment": float(row[8] or 0),
                "meta": row[9] or "{}",
            }
        finally:
            conn.close()

    async def search(
        self,
        query: str,
        k: int = 3,
        session_id: str | None = None,
        persona_id: str | None = None,
        *,
        user_id: str | None = None,
        relevance_only: bool = False,
        diagnostics: dict[str, Any] | None = None,
    ) -> list[HybridResult]:
        """Retrieve historical Astator events/memories relevant to the query.

        Args:
            query: User query.
            k: Maximum results.
            session_id: Unused; kept for retriever compatibility.
            persona_id: Unused; kept for retriever compatibility.
            user_id: Current sender id; required for privacy filtering.
            relevance_only: Return relevance scores without recency weighting.
            diagnostics: Optional diagnostics output.

        Returns:
            Synthetic HybridResult entries sourced from Astator.
        """
        if not user_id:
            return []
        state = await self.get_state(user_id)
        if not state:
            return []
        limit = max(1, min(self.max_items, k))
        query_tokens = self._tokens(query)
        if not query_tokens:
            return []
        items: list[dict[str, Any]] = []
        if self.service_client is not None and self.use_service:
            history = await self.service_client.get_history(
                str(user_id),
                self.scope_key,
                limit * 4,
                self.max_age_days,
            )
            items = self._normalize_service_history(history)
        if not items and self.db_path and Path(self.db_path).is_file():
            relationship_id = state.get("relationship_id")
            if relationship_id:
                try:
                    items = await asyncio.to_thread(
                        self._read_history, int(relationship_id), limit * 4
                    )
                except Exception as exc:
                    logger.warning("Azure Memory 读取 Astator 历史失败：%s", exc)
                    return []
        now = time.time()
        scored: list[HybridResult] = []
        for item in items:
            text = str(item.get("text") or item.get("summary") or "").strip()
            if not text:
                continue
            text_tokens = self._tokens(text)
            overlap = len(query_tokens & text_tokens)
            if overlap <= 0:
                continue
            relevance = overlap / max(1, len(query_tokens))
            importance = max(0.0, min(1.0, float(item.get("importance") or 0.5)))
            age_days = max(0.0, (now - float(item.get("created_at") or now)) / 86400)
            if age_days > self.max_age_days:
                continue
            recency = math.exp(-age_days / max(1.0, self.max_age_days / 3))
            score = (
                relevance
                if relevance_only
                else 0.55 * relevance + 0.30 * importance + 0.15 * recency
            )
            scored.append(
                HybridResult(
                    doc_id=int(item["fake_id"]),
                    final_score=round(score, 4),
                    rrf_score=0.0,
                    bm25_score=None,
                    vector_score=None,
                    content=text,
                    metadata={
                        "source": "astator",
                        "astator_kind": item["kind"],
                        "astator_scope": self.scope_key,
                        "astator_id": item["id"],
                        "user_id": user_id,
                        "importance": importance,
                        "create_time": float(item.get("created_at") or now),
                    },
                    score_breakdown={
                        "astator_relevance": round(relevance, 4),
                        "astator_importance": round(importance, 4),
                        "astator_recency": round(recency, 4),
                    },
                )
            )
        scored.sort(key=lambda item: item.final_score, reverse=True)
        if diagnostics is not None:
            diagnostics["astator_candidates"] = len(scored)
        return scored[:limit]

    def _normalize_service_history(
        self, history: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Convert service history items into the retriever's internal shape."""
        items: list[dict[str, Any]] = []
        for index, raw in enumerate(history or []):
            kind = str(raw.get("kind") or "memory")
            summary = str(raw.get("summary") or raw.get("text") or "").strip()
            if not summary:
                continue
            try:
                source_id = int(raw.get("id") or index)
            except (TypeError, ValueError):
                source_id = index
            if kind == "event":
                fake_id = -1_000_000 - source_id
                kind_label = f"event:{raw.get('event_kind') or 'event'}"
            else:
                fake_id = -2_000_000 - source_id
                kind_label = "memory"
            items.append(
                {
                    "fake_id": fake_id,
                    "id": source_id,
                    "kind": kind_label,
                    "text": summary,
                    "importance": float(raw.get("importance") or 0.5),
                    "created_at": float(raw.get("created_at") or 0),
                }
            )
        return items

    def _read_history(self, relationship_id: int, limit: int) -> list[dict[str, Any]]:
        uri = f"file:{Path(self.db_path).as_posix()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=1.5)
        try:
            events = conn.execute(
                "SELECT id, kind, summary, importance, created_at FROM events "
                "WHERE relationship_id = ? ORDER BY importance DESC, created_at DESC "
                "LIMIT ?",
                (relationship_id, limit),
            ).fetchall()
            memories = conn.execute(
                "SELECT id, summary, importance, created_at FROM memories "
                "WHERE relationship_id = ? ORDER BY importance DESC, created_at DESC "
                "LIMIT ?",
                (relationship_id, limit),
            ).fetchall()
        finally:
            conn.close()
        items: list[dict[str, Any]] = []
        for row in events:
            items.append(
                {
                    "fake_id": -1_000_000 - int(row[0]),
                    "id": int(row[0]),
                    "kind": f"event:{row[1]}",
                    "text": str(row[2] or "").strip(),
                    "importance": float(row[3] or 0.5),
                    "created_at": float(row[4] or 0),
                }
            )
        for row in memories:
            items.append(
                {
                    "fake_id": -2_000_000 - int(row[0]),
                    "id": int(row[0]),
                    "kind": "memory",
                    "text": str(row[1] or "").strip(),
                    "importance": float(row[2] or 0.5),
                    "created_at": float(row[3] or 0),
                }
            )
        return items

    def _tokens(self, text: str) -> set[str]:
        if self.text_processor is not None:
            try:
                return {
                    str(token).casefold()
                    for token in self.text_processor.tokenize(text)
                    if str(token).strip()
                }
            except Exception:
                pass
        tokens = {token.casefold() for token in _TOKEN_RE.findall(text or "")}
        for run in re.findall(r"[\u4e00-\u9fff]+", text or ""):
            tokens.update(run)
            tokens.update(run[index : index + 2] for index in range(len(run) - 1))
        return tokens
