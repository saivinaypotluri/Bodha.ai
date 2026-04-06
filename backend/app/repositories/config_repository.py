from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db.system_config import SystemConfig


class ConfigRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_all(self) -> dict[str, Any]:
        result = await self.session.execute(select(SystemConfig))
        rows = result.scalars().all()
        return {r.key: r.value for r in rows}

    async def get_value(self, key: str, default: Any = None) -> Any:
        row = await self.session.get(SystemConfig, key)
        if not row:
            return default
        inner = row.value
        if isinstance(inner, dict) and "value" in inner:
            return inner["value"]
        return inner

    async def upsert(self, key: str, value: dict[str, Any], updated_by: Any = None) -> None:
        row = await self.session.get(SystemConfig, key)
        if row:
            row.value = value
        else:
            self.session.add(SystemConfig(key=key, value=value, updated_by=updated_by))
        await self.session.flush()
