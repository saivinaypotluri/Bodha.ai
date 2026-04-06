import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_id, get_db, require_topic_access
from app.models.db.user import User
from app.repositories.topic_repository import TopicRepository
from app.utils.envelope import ok

router = APIRouter(prefix="/topics", tags=["topics"])


@router.get("")
async def list_topics(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, user_id)
    if not user:
        from app.core.exceptions import AuthError

        raise AuthError("Not found")
    repo = TopicRepository(db)
    topics = await repo.list_for_user(user_id, user.role == "admin")
    return ok(
        [{"id": str(t.id), "name": t.name, "description": t.description} for t in topics]
    )


@router.get("/{topic_id}")
async def get_topic(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = TopicRepository(db)
    t = await repo.get(topic_id)
    if not t:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Topic not found")
    return ok({"id": str(t.id), "name": t.name, "description": t.description})
