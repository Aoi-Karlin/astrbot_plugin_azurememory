"""Conditional LLM review for borderline memory recalls."""

from __future__ import annotations

import asyncio
import json
import re
import time
from dataclasses import dataclass
from typing import Any

from astrbot.api import logger

from ..retrieval.hybrid_retriever import HybridResult


@dataclass(slots=True)
class GateDecision:
    """Result of one conditional recall review."""

    relevant: bool
    conflict: bool
    reason: str = ""
    skipped: bool = False


class RecallGate:
    """Ask a small LLM only when a recall is genuinely ambiguous."""

    def __init__(self, context, config_manager, memory_engine=None) -> None:
        self.context = context
        self.config_manager = config_manager
        self.memory_engine = memory_engine
        self._cache: dict[tuple[str, tuple[int, ...]], tuple[float, GateDecision]] = {}

    def _config(self, key: str, default: Any) -> Any:
        try:
            return self.config_manager.get(f"recall_guard.{key}", default)
        except Exception:
            return default

    def _provider(self):
        provider_id = str(self._config("provider_id", "") or "").strip()
        if provider_id:
            try:
                provider = self.context.get_provider_by_id(provider_id=provider_id)
                if provider is not None:
                    return provider
            except Exception:
                logger.warning("Azure Memory 召回评审 Provider 解析失败", exc_info=True)
        provider = getattr(self.memory_engine, "llm_provider", None)
        return provider

    @staticmethod
    def _score(memory: HybridResult) -> float:
        breakdown = memory.score_breakdown or {}
        for key in ("rerank", "agentic_relevance", "final_score"):
            value = breakdown.get(key)
            if isinstance(value, (int, float)):
                return float(value)
        return float(memory.final_score or 0.0)

    def _should_run(
        self, query: str, memories: list[HybridResult]
    ) -> tuple[bool, list[str]]:
        if not memories or not bool(self._config("enabled", False)):
            return False, []
        low = float(self._config("low_score", 0.3) or 0.3)
        high = float(self._config("high_score", 0.6) or 0.6)
        score = self._score(memories[0])
        if not (low <= score < high):
            return False, []
        terms = self._config(
            "sensitive_terms",
            ["你记得吗", "上次", "之前", "我们", "记得", "说过", "答应", "关系", "称呼"],
        )
        if not isinstance(terms, list):
            terms = [str(terms)]
        hits = [str(term) for term in terms if str(term) and str(term) in query]
        return bool(hits), hits

    async def review(
        self,
        query: str,
        memories: list[HybridResult],
        sender_id: str,
        relationship_state: dict[str, Any] | None = None,
    ) -> GateDecision | None:
        """Review borderline candidates, or return None when the gate is skipped.

        Args:
            query: Current user message.
            memories: Retrieved candidates.
            sender_id: Current sender id, used for cross-user checks.
            relationship_state: Compact Astator state for context.

        Returns:
            A decision, or None when the gate does not run / cannot run.
        """
        should_run, _hits = self._should_run(query, memories)
        if not should_run:
            return None
        provider = self._provider()
        if provider is None:
            return None
        key = (query.strip()[:200], tuple(mem.doc_id for mem in memories[:3]))
        cached = self._cache.get(key)
        now = time.monotonic()
        ttl = max(0, int(self._config("cache_ttl_seconds", 60) or 0))
        if cached and now - cached[0] < ttl:
            return cached[1]

        conflict = any(
            str((mem.metadata or {}).get("user_id") or "") not in {"", sender_id}
            for mem in memories[:3]
        )
        state_text = json.dumps(relationship_state or {}, ensure_ascii=False)[:300]
        candidates = []
        for index, mem in enumerate(memories[:3], 1):
            candidates.append(
                f"{index}. [{mem.doc_id}] "
                f"{' '.join(str(mem.content or '').split())[:200]}"
            )
        prompt = (
            f"当前用户消息: {query[:300]}\n"
            f"关系状态: {state_text}\n"
            "候选记忆:\n" + "\n".join(candidates) + "\n\n"
            "判断这些记忆是否与当前对话相关，以及是否可能属于其他用户。\n"
            '只输出 JSON: {"relevant": true/false, "conflict": true/false, '
            '"reason": "一句话"}'
        )
        timeout = max(2, int(self._config("timeout_seconds", 8) or 8))
        try:
            response = await asyncio.wait_for(
                provider.text_chat(
                    prompt=prompt,
                    system_prompt="你是记忆召回评审器，只输出 JSON，不要输出解释。",
                    contexts=[],
                ),
                timeout=timeout,
            )
            text = getattr(response, "completion_text", "") or ""
            parsed = self._extract_json(text)
            if parsed is None:
                return None
            decision = GateDecision(
                relevant=bool(parsed.get("relevant", True)),
                conflict=bool(parsed.get("conflict", conflict)),
                reason=str(parsed.get("reason") or "")[:100],
            )
            if conflict:
                decision.conflict = True
            self._cache[key] = (now, decision)
            return decision
        except Exception:
            logger.warning("Azure Memory 召回评审失败，fail-open", exc_info=True)
            return None

    @staticmethod
    def _extract_json(text: str) -> dict[str, Any] | None:
        match = re.search(r"\{.*\}", text, re.S)
        if not match:
            return None
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            return None
        return data if isinstance(data, dict) else None
