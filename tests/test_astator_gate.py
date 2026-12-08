import sqlite3
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from astrbot_plugin_azurememory.core.retrieval.astator_retriever import (
    AstatorRelationshipRetriever,
)
from astrbot_plugin_azurememory.core.retrieval.hybrid_retriever import HybridResult
from astrbot_plugin_azurememory.core.review.recall_gate import RecallGate


def _astator_db(path: Path) -> None:
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE relationships (
            id INTEGER PRIMARY KEY, scope_key TEXT, user_id TEXT, stage TEXT,
            trust REAL, intimacy REAL, liking REAL, respect REAL, safety REAL,
            tension REAL, commitment REAL, meta TEXT
        );
        CREATE TABLE events (
            id INTEGER PRIMARY KEY, relationship_id INTEGER, kind TEXT,
            summary TEXT, importance REAL, created_at REAL
        );
        CREATE TABLE memories (
            id INTEGER PRIMARY KEY, relationship_id INTEGER, summary TEXT,
            importance REAL, created_at REAL
        );
        """
    )
    now = time.time()
    conn.execute(
        "INSERT INTO relationships VALUES (1,'g','u1','familiar',0.5,0.3,0.5,0.5,0.6,0,0.3,'{}')"
    )
    conn.execute(
        "INSERT INTO events VALUES (1,1,'promise','答应一起去看演唱会',0.9,?)",
        (now,),
    )
    conn.commit()
    conn.close()


@pytest.mark.asyncio
async def test_astator_retriever_is_user_scoped(tmp_path: Path):
    db = tmp_path / "astator.db"
    _astator_db(db)
    retriever = AstatorRelationshipRetriever({"db_path": str(db)})
    state = await retriever.get_state("u1")
    assert state and state["stage"] == "familiar"
    results = await retriever.search("演唱会", user_id="u1")
    assert results
    assert all(item.metadata["user_id"] == "u1" for item in results)
    assert await retriever.search("演唱会", user_id="u2") == []


class FakeConfig:
    def __init__(self, data):
        self.data = data

    def get(self, key, default=None):
        current = self.data
        for part in key.split("."):
            if not isinstance(current, dict) or part not in current:
                return default
            current = current[part]
        return current


class FakeProvider:
    def __init__(self, payload):
        self.payload = payload

    async def text_chat(self, **kwargs):
        return SimpleNamespace(completion_text=self.payload)


class FakeContext:
    def __init__(self, provider):
        self.provider = provider

    def get_provider_by_id(self, provider_id=None):
        return self.provider


def _memory(score: float, user_id: str = "u1") -> HybridResult:
    return HybridResult(
        doc_id=1,
        final_score=score,
        rrf_score=0.0,
        bm25_score=None,
        vector_score=None,
        content="上次答应去看演唱会",
        metadata={"user_id": user_id},
        score_breakdown={"rerank": score},
    )


@pytest.mark.asyncio
async def test_gate_only_runs_in_ambiguous_range():
    calls = {"count": 0}

    class CountingProvider(FakeProvider):
        async def text_chat(self, **kwargs):
            calls["count"] += 1
            return await super().text_chat(**kwargs)

    gate = RecallGate(
        FakeContext(CountingProvider('{"relevant": false, "conflict": false}')),
        FakeConfig(
            {
                "recall_guard": {
                    "enabled": True,
                    "provider_id": "small",
                    "sensitive_terms": ["上次"],
                }
            }
        ),
    )
    decision = await gate.review("上次说的", [_memory(0.45)], "u1")
    assert decision is not None and decision.relevant is False
    assert calls["count"] == 1
    assert await gate.review("上次说的", [_memory(0.9)], "u1") is None
    assert calls["count"] == 1


@pytest.mark.asyncio
async def test_gate_flags_cross_user_metadata():
    gate = RecallGate(
        FakeContext(FakeProvider('{"relevant": true, "conflict": false}')),
        FakeConfig(
            {
                "recall_guard": {
                    "enabled": True,
                    "provider_id": "small",
                    "sensitive_terms": ["上次"],
                }
            }
        ),
    )
    decision = await gate.review("上次说的", [_memory(0.45, "u2")], "u1")
    assert decision is not None and decision.conflict is True
