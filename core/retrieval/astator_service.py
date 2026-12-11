"""Client for Astator's read-only relationship plugin service."""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

SERVICE_PLUGIN_ID = "abyss/astrbot_plugin_astator"
SERVICE_ID = "relationship-state"


class AstatorServiceClient:
    """Resolve Astator's service lazily so plugin load order does not matter."""

    def __init__(self, context: Any) -> None:
        self.context = context

    async def _handle(self):
        """Return a live service handle, or None when AstrBot lacks the API."""
        registry = getattr(self.context, "service", None)
        if registry is None:
            return None
        try:
            return await registry.require(
                plugin_id=SERVICE_PLUGIN_ID,
                service_id=SERVICE_ID,
                timeout=0,
            )
        except Exception:
            return None

    async def get_state(
        self, user_id: str, scope_key: str = "g"
    ) -> dict[str, Any] | None:
        """Return Astator's current relationship state, if available."""
        handle = await self._handle()
        if handle is None:
            return None
        try:
            state = await handle.get_state(str(user_id), str(scope_key))
        except Exception:
            logger.debug("Astator 服务获取关系状态失败", exc_info=True)
            return None
        return state if isinstance(state, dict) else None

    async def get_history(
        self,
        user_id: str,
        scope_key: str = "g",
        limit: int = 12,
        max_age_days: int = 180,
    ) -> list[dict[str, Any]]:
        """Return Astator's recent shared events and memories, if available."""
        handle = await self._handle()
        if handle is None:
            return []
        try:
            items = await handle.get_history(
                str(user_id), str(scope_key), int(limit), int(max_age_days)
            )
        except Exception:
            logger.debug("Astator 服务获取关系历史失败", exc_info=True)
            return []
        return [item for item in items or [] if isinstance(item, dict)]
