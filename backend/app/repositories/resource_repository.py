import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db.resource import Resource
from app.models.db.resource_chunk import ResourceChunk


class ResourceRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_by_topic(self, topic_id: uuid.UUID) -> list[Resource]:
        q = select(Resource).where(Resource.topic_id == topic_id, Resource.deleted_at.is_(None))
        result = await self.session.execute(q)
        return list(result.scalars().all())

    async def get(self, resource_id: uuid.UUID) -> Resource | None:
        return await self.session.get(Resource, resource_id)

    async def add(self, resource: Resource) -> Resource:
        self.session.add(resource)
        await self.session.flush()
        return resource

    async def soft_delete(self, resource: Resource) -> None:
        from datetime import UTC, datetime

        from sqlalchemy import update

        resource.deleted_at = datetime.now(UTC)
        await self.session.execute(
            update(ResourceChunk)
            .where(ResourceChunk.resource_id == resource.id)
            .values(deleted_at=datetime.now(UTC))
        )
        await self.session.flush()

    async def add_chunks(self, chunks: list[ResourceChunk]) -> None:
        self.session.add_all(chunks)
        await self.session.flush()
