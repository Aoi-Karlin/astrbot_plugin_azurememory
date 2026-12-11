from types import SimpleNamespace

import pytest

from astrbot_plugin_azurememory.core.relations.relation_classifier import (
    RelationClassifier,
)
from astrbot_plugin_azurememory.tests.test_profile_manager import _make_engine


def _candidate(doc_id: int, text: str):
    return SimpleNamespace(doc_id=doc_id, content=text, metadata={})


@pytest.mark.asyncio
async def test_relation_classifier_parses_and_filters_ids():
    async def llm(prompt, system):
        return (
            '{"relations":[{"old_id":1,"relation":"REFINES","confidence":0.8,'
            '"prediction_error":0.4,"reason":"补充细节"},'
            '{"old_id":99,"relation":"SUPERSEDES","confidence":0.9}],'
            '"belief_updates":[{"hypothesis":"用户喜欢安静","direction":"support",'
            '"evidence":"选择了安静场所"}]}'
        )

    classifier = RelationClassifier(llm, {"max_candidates": 8})
    result = await classifier.classify(
        "用户喜欢安静的咖啡馆",
        {"key_facts": ["用户选择安静场所"]},
        [_candidate(1, "用户喜欢咖啡")],
    )
    assert len(result.relations) == 1
    assert result.relations[0].relation == "REFINES"
    assert result.relations[0].prediction_error == 0.4
    assert result.belief_updates[0]["direction"] == "support"


@pytest.mark.asyncio
async def test_relation_lifecycle_tables_and_beliefs(tmp_path):
    engine = await _make_engine(tmp_path)
    try:
        old_id = await engine.add_memory("旧记忆", importance=0.6)
        new_id = await engine.add_memory("新记忆", importance=0.7)
        await engine.add_memory_relation(
            new_id, old_id, "CONTRADICTS", 0.7, 0.5, "说法冲突"
        )
        cursor = await engine.db_connection.execute(
            "SELECT relation, confidence FROM memory_relations "
            "WHERE new_memory_id=? AND old_memory_id=?",
            (new_id, old_id),
        )
        assert tuple(await cursor.fetchone()) == ("CONTRADICTS", 0.7)
        await engine.apply_belief_update(
            "scope", "persona", "用户喜欢社交", "support", new_id, 0.3
        )
        cursor = await engine.db_connection.execute(
            "SELECT confidence FROM memory_beliefs "
            "WHERE scope='scope' AND hypothesis='用户喜欢社交'"
        )
        confidence = (await cursor.fetchone())[0]
        assert 0.5 < confidence < 0.7
    finally:
        await engine.close()
