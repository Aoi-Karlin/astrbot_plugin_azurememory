"""Page API for the cognitive layer: raw evidence, relation edges and beliefs."""

from __future__ import annotations

from typing import Any

from quart import request

from astrbot.api import logger

from .utils import PageApiUtils


def _row_dict(row: Any) -> dict[str, Any]:
    """Convert an ``aiosqlite.Row`` or mapping into a plain dict."""
    if isinstance(row, dict):
        return dict(row)
    try:
        return {key: row[key] for key in row.keys()}
    except Exception:
        return dict(row)


class CognitionHandler:
    """Expose the dual-layer view: episodic evidence and its cognition."""

    RELATION_LIMIT = 60
    BELIEF_LIMIT = 40

    def __init__(self, utils: PageApiUtils) -> None:
        self.utils = utils

    async def get_memory_cognition(self, memory_engine) -> dict[str, Any]:
        """Return one memory's tags, relation edges and related beliefs."""
        query = request.args
        try:
            memory_id = int(query.get("memory_id", ""))
        except (TypeError, ValueError):
            return self.utils.error("memory_id 必须是整数")

        memory = await memory_engine.get_memory_record(memory_id)
        if not memory:
            return self.utils.error("记忆不存在")

        metadata = self.utils.normalize_metadata(memory.get("metadata"))
        atoms = await self._load_atoms(memory_engine, memory_id)
        relations = await self._load_relations(memory_engine, memory_id)
        beliefs = await self._load_beliefs(memory_engine, memory_id, metadata)

        return self.utils.ok(
            {
                "memory": {
                    "id": memory.get("id"),
                    "doc_id": memory.get("doc_id"),
                    "text": memory.get("text"),
                    "created_at": memory.get("created_at"),
                    "updated_at": memory.get("updated_at"),
                },
                "tags": {
                    "status": metadata.get("status", "active"),
                    "importance": metadata.get("importance"),
                    "memory_type": metadata.get("memory_type", "GENERAL"),
                    "scope": metadata.get("session_id"),
                    "persona_id": metadata.get("persona_id"),
                    "visibility": metadata.get("visibility", "public"),
                    "topics": metadata.get("topics") or [],
                    "participants": metadata.get("participants") or [],
                    "key_facts": metadata.get("key_facts") or [],
                    "summary_schema_version": metadata.get("summary_schema_version"),
                    "superseded_by": metadata.get("superseded_by"),
                    "superseded_at": metadata.get("superseded_at"),
                    "superseded_memory_ids": metadata.get("superseded_memory_ids") or [],
                    "atom_types": sorted(
                        {str(atom.get("atom_type") or "UNKNOWN") for atom in atoms}
                    ),
                    "dedup_merge_count": metadata.get("dedup_merge_count") or 0,
                },
                "atoms": atoms,
                "relations_out": relations["out"],
                "relations_in": relations["in"],
                "beliefs": beliefs,
            }
        )

    async def _load_atoms(self, memory_engine, memory_id: int) -> list[dict[str, Any]]:
        """Read persisted memory atoms (classification tags) for one memory."""
        store = getattr(memory_engine, "atom_store", None)
        if store is None:
            return []
        try:
            atoms = await store.get_by_parent(memory_id)
        except Exception:
            logger.warning(
                f"[PageAPI] 读取记忆原子失败 memory_id={memory_id}", exc_info=True
            )
            return []
        result: list[dict[str, Any]] = []
        for atom in atoms or []:
            if isinstance(atom, dict):
                item = dict(atom)
            else:
                item = {
                    "id": getattr(atom, "atom_id", None)
                    or getattr(atom, "id", None),
                    "atom_type": getattr(atom, "atom_type", None),
                    "content": getattr(atom, "content", None),
                    "importance": getattr(atom, "importance", None),
                    "status": getattr(atom, "status", None),
                    "confidence": getattr(atom, "confidence", None),
                    "entities": getattr(atom, "entities", None),
                }
            atom_type = item.get("atom_type") or item.get("type") or "UNKNOWN"
            if hasattr(atom_type, "value"):
                atom_type = atom_type.value
            result.append(
                {
                    "id": item.get("id"),
                    "atom_type": str(atom_type),
                    "content": str(item.get("content") or "")[:300],
                    "importance": item.get("importance"),
                    "status": item.get("status"),
                    "confidence": item.get("confidence"),
                    "entities": item.get("entities") or [],
                }
            )
        return result

    async def _load_relations(self, memory_engine, memory_id: int):
        """Return outgoing (this memory is new) and incoming relation edges."""
        out_rows: list[Any] = []
        in_rows: list[Any] = []
        try:
            cursor = await memory_engine.db_connection.execute(
                "SELECT r.id, r.old_memory_id AS other_id, r.relation, "
                "r.confidence, r.prediction_error, r.reason, r.created_at, "
                "d.text AS other_text, d.metadata AS other_metadata "
                "FROM memory_relations r "
                "LEFT JOIN documents d ON d.id = r.old_memory_id "
                "WHERE r.new_memory_id = ? ORDER BY r.created_at DESC LIMIT ?",
                (memory_id, self.RELATION_LIMIT),
            )
            out_rows = list(await cursor.fetchall())
            cursor = await memory_engine.db_connection.execute(
                "SELECT r.id, r.new_memory_id AS other_id, r.relation, "
                "r.confidence, r.prediction_error, r.reason, r.created_at, "
                "d.text AS other_text, d.metadata AS other_metadata "
                "FROM memory_relations r "
                "LEFT JOIN documents d ON d.id = r.new_memory_id "
                "WHERE r.old_memory_id = ? ORDER BY r.created_at DESC LIMIT ?",
                (memory_id, self.RELATION_LIMIT),
            )
            in_rows = list(await cursor.fetchall())
        except Exception:
            logger.warning(
                f"[PageAPI] 读取记忆关系失败 memory_id={memory_id}", exc_info=True
            )
            return {"out": [], "in": []}
        return {
            "out": [self._relation_item(row) for row in out_rows],
            "in": [self._relation_item(row) for row in in_rows],
        }

    def _relation_item(self, row: Any) -> dict[str, Any]:
        item = _row_dict(row)
        other_meta = self.utils.normalize_metadata(item.get("other_metadata"))
        summary = str(other_meta.get("persona_summary") or item.get("other_text") or "")
        return {
            "relation": item.get("relation"),
            "confidence": item.get("confidence"),
            "prediction_error": item.get("prediction_error"),
            "reason": item.get("reason"),
            "created_at": item.get("created_at"),
            "other_memory_id": item.get("other_id"),
            "other_summary": summary[:220],
        }

    async def _load_beliefs(
        self, memory_engine, memory_id: int, metadata: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Return beliefs that cite this memory, plus the scope's top beliefs."""
        rows: list[Any] = []
        try:
            cursor = await memory_engine.db_connection.execute(
                "SELECT hypothesis, confidence, conditions, evidence_memory_id, "
                "prediction_error, updated_at FROM memory_beliefs "
                "WHERE evidence_memory_id = ? ORDER BY updated_at DESC LIMIT ?",
                (memory_id, self.BELIEF_LIMIT),
            )
            rows.extend(list(await cursor.fetchall()))
            scope = metadata.get("session_id")
            if scope:
                cursor = await memory_engine.db_connection.execute(
                    "SELECT hypothesis, confidence, conditions, evidence_memory_id, "
                    "prediction_error, updated_at FROM memory_beliefs "
                    "WHERE scope = ? ORDER BY confidence DESC, updated_at DESC LIMIT ?",
                    (scope, self.BELIEF_LIMIT),
                )
                rows.extend(list(await cursor.fetchall()))
        except Exception:
            logger.warning(
                f"[PageAPI] 读取信念失败 memory_id={memory_id}", exc_info=True
            )
            return []
        seen: set[tuple[str, int | None]] = set()
        items: list[dict[str, Any]] = []
        for row in rows:
            item = _row_dict(row)
            key = (str(item.get("hypothesis")), item.get("evidence_memory_id"))
            if key in seen:
                continue
            seen.add(key)
            items.append(
                {
                    "hypothesis": item.get("hypothesis"),
                    "confidence": item.get("confidence"),
                    "conditions": item.get("conditions") or "",
                    "evidence_memory_id": item.get("evidence_memory_id"),
                    "prediction_error": item.get("prediction_error"),
                    "updated_at": item.get("updated_at"),
                    "from_this_memory": item.get("evidence_memory_id") == memory_id,
                }
            )
        return items

    async def list_memories_by_relation(self, memory_engine) -> dict[str, Any]:
        """List memories involved in a relation type, newest first.

        Query args:
            relation: one of the relation taxonomy values (required)
            keyword: optional text filter on memory text
            page/page_size: pagination (page_size capped at 100)
        """
        from ..relations.types import RELATION_TYPES

        query = request.args
        relation = str(query.get("relation", "")).strip().upper()
        if relation not in RELATION_TYPES:
            return self.utils.error("未知的关系类型")
        keyword = str(query.get("keyword", "")).strip()
        try:
            page = max(1, int(query.get("page", 1)))
            page_size = min(100, max(1, int(query.get("page_size", 20))))
        except (TypeError, ValueError):
            return self.utils.error("分页参数无效")

        ids_sql = (
            "SELECT old_memory_id AS mid FROM memory_relations WHERE relation = ? "
            "UNION SELECT new_memory_id AS mid FROM memory_relations WHERE relation = ?"
        )
        where = ["d.id = mid"]
        keyword_params: list[Any] = []
        if keyword:
            where.append("d.text LIKE ?")
            keyword_params.append(f"%{keyword}%")
        where_sql = " AND ".join(where)
        offset = (page - 1) * page_size
        try:
            cursor = await memory_engine.db_connection.execute(
                f"SELECT COUNT(DISTINCT d.id) FROM ({ids_sql}) AS rid "
                f"JOIN documents d ON {where_sql}",
                (relation, relation, *keyword_params),
            )
            total = int((await cursor.fetchone())[0] or 0)

            cursor = await memory_engine.db_connection.execute(
                "SELECT d.id, d.text, d.metadata, d.created_at, d.updated_at, "
                "(SELECT COUNT(*) FROM memory_relations r "
                " WHERE r.relation = ? AND (r.new_memory_id = d.id OR r.old_memory_id = d.id)) "
                "AS relation_count "
                f"FROM ({ids_sql}) AS rid JOIN documents d ON {where_sql} "
                "ORDER BY d.created_at DESC LIMIT ? OFFSET ?",
                (relation, relation, relation, *keyword_params, page_size + 1, offset),
            )
            rows = list(await cursor.fetchall())
        except Exception:
            logger.warning(
                f"[PageAPI] 按关系筛选记忆失败 relation={relation}", exc_info=True
            )
            return self.utils.error("关系筛选失败")

        has_more = len(rows) > page_size
        rows = rows[:page_size]
        items: list[dict[str, Any]] = []
        for row in rows:
            item = _row_dict(row)
            metadata = self.utils.normalize_metadata(item.get("metadata"))
            summary = str(
                metadata.get("persona_summary")
                or metadata.get("canonical_summary")
                or item.get("text")
                or ""
            )
            if len(summary) > 200:
                summary = summary[:200] + "…"
            items.append(
                {
                    "id": item.get("id"),
                    "summary": summary,
                    "created_at": item.get("created_at"),
                    "updated_at": item.get("updated_at"),
                    "relation_count": item.get("relation_count"),
                    "metadata": {
                        key: metadata[key]
                        for key in ("importance", "status", "memory_type", "superseded_by")
                        if key in metadata
                    },
                }
            )
        return self.utils.ok(
            {
                "items": items,
                "total": total,
                "page": page,
                "page_size": page_size,
                "has_more": has_more,
                "relation": relation,
                "keyword": keyword,
            }
        )

    async def list_recent_relations(self, memory_engine) -> dict[str, Any]:
        """Recent relation edges across all memories, for the overview list."""
        try:
            limit = min(200, max(1, int(request.args.get("limit", 50))))
        except (TypeError, ValueError):
            limit = 50
        try:
            cursor = await memory_engine.db_connection.execute(
                "SELECT r.relation, COUNT(*) AS total, "
                "AVG(r.confidence) AS avg_confidence "
                "FROM memory_relations r GROUP BY r.relation ORDER BY total DESC"
            )
            counts = [_row_dict(row) for row in await cursor.fetchall()]
            cursor = await memory_engine.db_connection.execute(
                "SELECT r.id, r.new_memory_id, r.old_memory_id, r.relation, "
                "r.confidence, r.prediction_error, r.reason, r.created_at, "
                "dn.text AS new_text, do.text AS old_text "
                "FROM memory_relations r "
                "LEFT JOIN documents dn ON dn.id = r.new_memory_id "
                "LEFT JOIN documents do ON do.id = r.old_memory_id "
                "ORDER BY r.created_at DESC LIMIT ?",
                (limit,),
            )
            edges = [_row_dict(row) for row in await cursor.fetchall()]
        except Exception:
            logger.warning("[PageAPI] 读取关系总览失败", exc_info=True)
            return self.utils.error("关系表读取失败")
        for edge in edges:
            edge["new_summary"] = str(edge.pop("new_text", "") or "")[:220]
            edge["old_summary"] = str(edge.pop("old_text", "") or "")[:220]
        return self.utils.ok({"counts": counts, "edges": edges})
