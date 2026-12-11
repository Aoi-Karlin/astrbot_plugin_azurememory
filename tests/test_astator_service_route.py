"""Astator plugin-service consumption in the third retrieval route."""

import time
from types import SimpleNamespace

import pytest

from astrbot_plugin_azurememory.core.retrieval.astator_retriever import (
    AstatorRelationshipRetriever,
)
from astrbot_plugin_azurememory.core.retrieval.astator_service import (
    AstatorServiceClient,
    SERVICE_ID,
    SERVICE_PLUGIN_ID,
)


class FakeAstatorService:
    def __init__(self, state=None, history=None):
        self.state = state
        self.history = history or []
        self.history_calls = []

    async def get_state(self, user_id, scope_key="g"):
        return self.state

    async def get_history(self, user_id, scope_key="g", limit=12, max_age_days=180):
        self.history_calls.append((user_id, scope_key, limit, max_age_days))
        return self.history


@pytest.mark.asyncio
async def test_service_route_contributes_history_without_database():
    now = time.time()
    service = FakeAstatorService(
        state={"relationship_id": 7, "stage": "familiar", "trust": 0.6},
        history=[
            {
                "id": 1,
                "kind": "event",
                "event_kind": "promise",
                "summary": "答应一起去看演唱会",
                "importance": 0.9,
                "created_at": now,
            },
            {
                "id": 2,
                "kind": "memory",
                "summary": "一起在深夜散步",
                "importance": 0.5,
                "created_at": now,
            },
        ],
    )
    retriever = AstatorRelationshipRetriever(
        {"db_path": "", "scope_key": "g", "max_items": 3},
        service_client=service,
    )

    results = await retriever.search("演唱会", k=3, user_id="u1")

    assert results
    assert results[0].metadata["source"] == "astator"
    assert results[0].metadata["astator_scope"] == "g"
    assert results[0].metadata["user_id"] == "u1"
    assert service.history_calls[0][:2] == ("u1", "g")


@pytest.mark.asyncio
async def test_service_route_stays_empty_without_relationship():
    service = FakeAstatorService(state=None, history=[])
    retriever = AstatorRelationshipRetriever(
        {"db_path": "", "scope_key": "g"},
        service_client=service,
    )

    assert await retriever.search("演唱会", k=3, user_id="u1") == []


@pytest.mark.asyncio
async def test_service_client_returns_none_without_registry():
    client = AstatorServiceClient(SimpleNamespace())
    assert await client.get_state("u1") is None
    assert await client.get_history("u1") == []


@pytest.mark.asyncio
async def test_service_client_calls_registered_handle():
    class Handle:
        async def get_state(self, user_id, scope_key="g"):
            return {"stage": "close", "user_id": user_id, "scope_key": scope_key}

        async def get_history(self, user_id, scope_key="g", limit=12, max_age_days=180):
            return [{"kind": "memory", "summary": "一起看演出", "importance": 0.8}]

    class Registry:
        async def require(self, *, plugin_id, service_id, timeout=0):
            assert plugin_id == SERVICE_PLUGIN_ID
            assert service_id == SERVICE_ID
            assert timeout == 0
            return Handle()

    client = AstatorServiceClient(SimpleNamespace(service=Registry()))

    state = await client.get_state("u1", "g")
    assert state["stage"] == "close"
    assert (await client.get_history("u1"))[0]["summary"] == "一起看演出"
