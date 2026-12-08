"""Cognition page API: raw tags, relation edges and beliefs."""

import json
from types import SimpleNamespace

import pytest

from astrbot_plugin_azurememory.core.page_api_modules import cognition_handler
from astrbot_plugin_azurememory.core.page_api_modules.cognition_handler import (
    CognitionHandler,
)
from astrbot_plugin_azurememory.core.page_api_modules.utils import PageApiUtils

from .test_profile_manager import _make_engine


def _request(args: dict[str, str]):
    return SimpleNamespace(args=args)


@pytest.fixture
def handler(monkeypatch):
    def fake_request(args):
        monkeypatch.setattr(cognition_handler, "request", fake_request)
        return fake_request

    return CognitionHandler(PageApiUtils())


@pytest.mark.asyncio
async def test_memory_cognition_returns_tags_relations_and_beliefs(tmp_path, monkeypatch):
    engine = await _make_engine(tmp_path)
    handler = CognitionHandler(PageApiUtils())
    try:
        async with engine._write_transaction() as connection:
            await connection.execute(
                "INSERT INTO documents(id, doc_id, text, metadata, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (
                    1,
                    "doc-1",
                    "用户不喜欢人多的地方",
                    json.dumps(
                        {
                            "session_id": "scope-1",
                            "topics": ["社交"],
                            "participants": ["u1"],
                            "key_facts": ["不喜欢人群"],
                            "importance": 0.6,
                        },
                        ensure_ascii=False,
                    ),
                    "2026-12-01 00:00:00",
                    "2026-12-01 00:00:00",
                ),
            )
            await connection.execute(
                "INSERT INTO documents(id, doc_id, text, metadata, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (
                    2,
                    "doc-2",
                    "用户参加了大型音乐节",
                    json.dumps(
                        {
                            "session_id": "scope-1",
                            "topics": ["社交", "音乐"],
                            "participants": ["u1"],
                            "importance": 0.7,
                        },
                        ensure_ascii=False,
                    ),
                    "2026-12-02 00:00:00",
                    "2026-12-02 00:00:00",
                ),
            )
        await engine.add_memory_relation(2, 1, "EXCEPTION", 0.9, 0.4, "音乐节是例外")
        await engine.apply_belief_update(
            "scope-1", "", "用户在人多的场合也会开心", "condition", 2, 0.4
        )
        monkeypatch.setattr(
            cognition_handler,
            "request",
            SimpleNamespace(args={"memory_id": "2"}),
        )
        result = await handler.get_memory_cognition(engine)
    finally:
        await engine.close()

    assert result["status"] == "ok", result.get("message")
    data = result["data"]
    assert data["tags"]["topics"] == ["社交", "音乐"]
    assert data["tags"]["key_facts"] == []
    assert data["relations_out"][0]["relation"] == "EXCEPTION"
    assert data["relations_out"][0]["other_memory_id"] == 1
    assert data["relations_in"] == []
    assert any(b["from_this_memory"] for b in data["beliefs"])


@pytest.mark.asyncio
async def test_memory_cognition_rejects_missing_memory(tmp_path, monkeypatch):
    engine = await _make_engine(tmp_path)
    handler = CognitionHandler(PageApiUtils())
    monkeypatch.setattr(
        cognition_handler, "request", SimpleNamespace(args={"memory_id": "999"})
    )
    try:
        result = await handler.get_memory_cognition(engine)
    finally:
        await engine.close()
    assert result["status"] == "error"


@pytest.mark.asyncio
async def test_recent_relations_groups_counts(tmp_path, monkeypatch):
    engine = await _make_engine(tmp_path)
    handler = CognitionHandler(PageApiUtils())
    monkeypatch.setattr(
        cognition_handler, "request", SimpleNamespace(args={"limit": "10"})
    )
    try:
        a = await engine.add_memory("A", importance=0.5)
        b = await engine.add_memory("B", importance=0.5)
        c = await engine.add_memory("C", importance=0.5)
        await engine.add_memory_relation(b, a, "REFINES", 0.8)
        await engine.add_memory_relation(c, b, "SUPPORTS", 0.7)
        result = await handler.list_recent_relations(engine)
    finally:
        await engine.close()
    assert result["status"] == "ok"
    relations = {row["relation"] for row in result["data"]["counts"]}
    assert relations == {"REFINES", "SUPPORTS"}


async def _seed_memories(engine, rows):
    async with engine._write_transaction() as connection:
        for item in rows:
            await connection.execute(
                "INSERT INTO documents(id, doc_id, text, metadata, created_at, updated_at) "
                "VALUES(?,?,?,?,?,?)",
                (
                    item["id"],
                    f"doc-{item['id']}",
                    item["text"],
                    json.dumps(
                        {"session_id": "scope-1", "importance": 0.5},
                        ensure_ascii=False,
                    ),
                    item["created_at"],
                    item["created_at"],
                ),
            )


@pytest.mark.asyncio
async def test_relation_filter_returns_involved_memories(tmp_path, monkeypatch):
    engine = await _make_engine(tmp_path)
    handler = CognitionHandler(PageApiUtils())
    monkeypatch.setattr(
        cognition_handler,
        "request",
        SimpleNamespace(args={"relation": "REFINES", "page": "1", "page_size": "20"}),
    )
    try:
        await _seed_memories(
            engine,
            [
                {"id": 1, "text": "一", "created_at": "2026-12-01 00:00:00"},
                {"id": 2, "text": "二", "created_at": "2026-12-02 00:00:00"},
                {"id": 3, "text": "三", "created_at": "2026-12-03 00:00:00"},
            ],
        )
        await engine.add_memory_relation(2, 1, "REFINES", 0.8)
        await engine.add_memory_relation(3, 2, "SUPPORTS", 0.7)
        await engine.add_memory_relation(3, 1, "REFINES", 0.6)
        result = await handler.list_memories_by_relation(engine)
    finally:
        await engine.close()

    assert result["status"] == "ok"
    data = result["data"]
    assert data["relation"] == "REFINES"
    assert data["total"] == 3
    assert [item["id"] for item in data["items"]] == [3, 2, 1]
    assert data["has_more"] is False


@pytest.mark.asyncio
async def test_relation_filter_keyword_and_invalid_type(tmp_path, monkeypatch):
    engine = await _make_engine(tmp_path)
    handler = CognitionHandler(PageApiUtils())
    try:
        await _seed_memories(
            engine,
            [
                {"id": 1, "text": "早餐吃了小笼包", "created_at": "2026-12-01 00:00:00"},
                {"id": 2, "text": "晚上聊塔防", "created_at": "2026-12-02 00:00:00"},
            ],
        )
        await engine.add_memory_relation(2, 1, "SUPPORTS", 0.7)

        monkeypatch.setattr(
            cognition_handler,
            "request",
            SimpleNamespace(
                args={"relation": "SUPPORTS", "keyword": "小笼包", "page_size": "20"}
            ),
        )
        filtered = await handler.list_memories_by_relation(engine)
        assert filtered["status"] == "ok"
        assert [item["id"] for item in filtered["data"]["items"]] == [1]

        monkeypatch.setattr(
            cognition_handler,
            "request",
            SimpleNamespace(args={"relation": "NOT_A_RELATION"}),
        )
        invalid = await handler.list_memories_by_relation(engine)
        assert invalid["status"] == "error"
    finally:
        await engine.close()
