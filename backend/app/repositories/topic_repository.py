import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db.topic import Topic
from app.models.db.topic_user_access import TopicUserAccess


class TopicRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_for_user(self, user_id: uuid.UUID, is_admin: bool) -> list[Topic]:
        if is_admin:
            q = select(Topic).where(Topic.deleted_at.is_(None))
        else:
            q = (
                select(Topic)
                .join(TopicUserAccess, TopicUserAccess.topic_id == Topic.id)
                .where(TopicUserAccess.user_id == user_id, Topic.deleted_at.is_(None))
            )
        result = await self.session.execute(q)
        return list(result.scalars().unique().all())

    async def get(self, topic_id: uuid.UUID) -> Topic | None:
        return await self.session.get(Topic, topic_id)

    async def create(self, topic: Topic) -> Topic:
        self.session.add(topic)
        await self.session.flush()
        return topic

    async def soft_delete(self, topic: Topic) -> None:
        from datetime import UTC, datetime

        topic.deleted_at = datetime.now(UTC)
        await self.session.flush()
