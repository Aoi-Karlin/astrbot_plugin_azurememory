"""LLM-based classification of how a new memory relates to old memories.

This module deliberately does not mutate storage. It only discovers
candidates, asks for a typed relation, validates the answer, and returns a
decision object for the lifecycle layer.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from astrbot.api import logger

from .types import RELATION_TYPES

SYSTEM_PROMPT = """你是长期记忆关系分类器。你只判断新旧记忆之间的关系，不总结、不改写、不删除。
只输出 JSON，不要输出解释或 Markdown。"""

RELATION_RULES = """关系只能是以下之一：
- SUPERSEDES：新记忆明确取代旧记忆（永久状态改变、旧信息已失效）。只有非常确定时才用。
- CONTRADICTS：新旧冲突，但无法确认谁正确。保留双方。
- REFINES：新记忆补充或细化旧记忆，旧结论仍大体成立。
- DUPLICATES：内容实质重复，只是措辞不同。
- SUPPORTS：新记忆支持旧记忆，增加证据。
- TEMPORAL_VARIANT：两条都在各自时间成立，常见于阶段/状态变化。
- EXCEPTION：新记忆是旧规则/偏好的例外，旧规则通常仍成立。
- UNRELATED：语义相近但实际无关系，不处理。

判定要求：
1. 不确定时选 CONTRADICTS 或 UNRELATED，不要轻易选 SUPERSEDES。
2. 时间变化优先考虑 TEMPORAL_VARIANT，不要误判为 SUPERSEDES。
3. 一次例外优先 EXCEPTION，不要误判为 CONTRADICTS。
4. 每条关系给出 confidence 0-1；SUPERSEDES 低于 0.8 时系统不会自动弃用。
5. prediction_error 表示新证据与旧认知的差异程度（0-1），不是矛盾本身；没有旧预期就填 0。
6. 最多输出 3 条关系；old_id 必须来自候选。
7. 如果新证据足以修正角色对用户的信念，可给 belief_updates（最多 3 条）：
   hypothesis（不超过80字）、direction（support|contradict|condition）、
   evidence（不超过80字）。没有就省略。
"""


@dataclass(slots=True)
class Relation:
    """One validated relation between a new and an old memory."""

    old_id: int
    relation: str
    confidence: float
    prediction_error: float = 0.0
    reason: str = ""


@dataclass(slots=True)
class RelationResult:
    """All relations and optional belief revisions for one write."""

    relations: list[Relation] = field(default_factory=list)
    belief_updates: list[dict[str, str]] = field(default_factory=list)


class RelationClassifier:
    """Ask one small LLM call to classify candidate memories."""

    def __init__(
        self,
        llm_call: Callable[[str, str], Awaitable[str]],
        config: dict[str, Any],
    ) -> None:
        self.llm_call = llm_call
        self.config = config or {}

    async def classify(
        self,
        content: str,
        metadata: dict[str, Any],
        candidates: list[Any],
    ) -> RelationResult:
        """Classify a new memory against candidate memories.

        Args:
            content: New memory summary.
            metadata: New memory metadata.
            candidates: Objects with ``doc_id`` and ``content`` attributes.

        Returns:
            Validated relations and belief updates; empty on any safe failure.
        """
        if not candidates:
            return RelationResult()
        max_candidates = max(1, min(8, int(self.config.get("max_candidates", 8) or 8)))
        candidate_lines = []
        allowed: set[int] = set()
        for candidate in candidates[:max_candidates]:
            doc_id = int(getattr(candidate, "doc_id", 0) or 0)
            if doc_id <= 0:
                continue
            allowed.add(doc_id)
            summary = " ".join(str(getattr(candidate, "content", "") or "").split())
            candidate_lines.append(f"[{doc_id}] {summary[:500]}")
        if not allowed:
            return RelationResult()
        facts = metadata.get("key_facts") if isinstance(metadata, dict) else None
        fact_text = "；".join(str(item) for item in facts[:5]) if isinstance(facts, list) else ""
        prompt = (
            "新记忆：\n"
            f"{' '.join(str(content or '').split())[:800]}\n"
            f"关键事实：{fact_text[:400]}\n\n"
            "旧记忆候选：\n" + "\n".join(candidate_lines) + "\n\n"
            f"{RELATION_RULES}\n"
            '输出格式：{"relations":[{"old_id":1,"relation":"REFINES",'
            '"confidence":0.8,"prediction_error":0.3,"reason":"..."}],'
            '"belief_updates":[{"hypothesis":"...","direction":"support","evidence":"..."}]}'
        )
        try:
            text = await self.llm_call(prompt, SYSTEM_PROMPT)
        except Exception:
            logger.warning("Azure Memory 关系分类调用失败，按无关系处理", exc_info=True)
            return RelationResult()
        return self._parse(text, allowed)

    def _parse(self, text: str, allowed: set[int]) -> RelationResult:
        match = re.search(r"\{.*\}", text or "", re.S)
        if not match:
            return RelationResult()
        try:
            data = json.loads(match.group(0))
        except json.JSONDecodeError:
            logger.warning("Azure Memory 关系分类返回非法 JSON")
            return RelationResult()
        if not isinstance(data, dict):
            return RelationResult()
        relations: list[Relation] = []
        raw_relations = data.get("relations")
        if isinstance(raw_relations, list):
            for raw in raw_relations[:3]:
                if not isinstance(raw, dict):
                    continue
                try:
                    old_id = int(raw.get("old_id"))
                except (TypeError, ValueError):
                    continue
                relation = str(raw.get("relation") or "").strip().upper()
                if old_id not in allowed or relation not in RELATION_TYPES:
                    continue
                try:
                    confidence = float(raw.get("confidence", 0.5))
                except (TypeError, ValueError):
                    confidence = 0.5
                try:
                    prediction_error = float(raw.get("prediction_error", 0.0))
                except (TypeError, ValueError):
                    prediction_error = 0.0
                relations.append(
                    Relation(
                        old_id=old_id,
                        relation=relation,
                        confidence=max(0.0, min(1.0, confidence)),
                        prediction_error=max(0.0, min(1.0, prediction_error)),
                        reason=" ".join(str(raw.get("reason") or "").split())[:160],
                    )
                )
        beliefs: list[dict[str, str]] = []
        raw_beliefs = data.get("belief_updates")
        if isinstance(raw_beliefs, list):
            for raw in raw_beliefs[:3]:
                if not isinstance(raw, dict):
                    continue
                hypothesis = " ".join(str(raw.get("hypothesis") or "").split())[:80]
                direction = str(raw.get("direction") or "").strip().lower()
                if not hypothesis or direction not in {"support", "contradict", "condition"}:
                    continue
                beliefs.append(
                    {
                        "hypothesis": hypothesis,
                        "direction": direction,
                        "evidence": " ".join(str(raw.get("evidence") or "").split())[:80],
                    }
                )
        return RelationResult(relations=relations, belief_updates=beliefs)
