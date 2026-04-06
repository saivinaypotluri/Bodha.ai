from typing import Annotated
from uuid import UUID

from fastapi import Cookie, Depends, Header
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AuthError, ForbiddenError, NotFoundError, TopicAccessError
from app.db.session import get_db
from app.models.db.topic import Topic
from app.models.db.topic_user_access import TopicUserAccess
from app.models.db.user import User


async def get_optional_token(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> str | None:
    if not authorization or not authorization.startswith("Bearer "):
        return None
    return authorization.removeprefix("Bearer ").strip()


async def get_current_user_id(
    token: Annotated[str | None, Depends(get_optional_token)],
) -> UUID:
    if not token:
        raise AuthError("Not authenticated")
    from app.core.security import verify_token_payload

    payload = verify_token_payload(token)
    sub = payload.get("sub")
    if not sub:
        raise AuthError("Invalid token payload")
    return UUID(str(sub))


async def require_admin(
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UUID:
    result = await db.execute(select(User).where(User.id == user_id, User.deleted_at.is_(None)))
    user = result.scalar_one_or_none()
    if not user or user.role != "admin":
        raise ForbiddenError("Admin only")
    return user_id


async def require_topic_access(
    topic_id: UUID,
    user_id: Annotated[UUID, Depends(get_current_user_id)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> UUID:
    user = await db.get(User, user_id)
    if not user or user.deleted_at is not None:
        raise AuthError("Not authenticated")
    if user.role == "admin":
        topic = await db.get(Topic, topic_id)
        if not topic or topic.deleted_at is not None:
            raise NotFoundError("Topic not found")
        return topic_id

    q = await db.execute(
        select(TopicUserAccess).where(
            TopicUserAccess.topic_id == topic_id,
            TopicUserAccess.user_id == user_id,
        )
    )
    if q.scalar_one_or_none() is None:
        raise TopicAccessError("No access to this topic")
    topic = await db.get(Topic, topic_id)
    if not topic or topic.deleted_at is not None:
        raise NotFoundError("Topic not found")
    return topic_id


def get_refresh_cookie(
    refresh_token: Annotated[str | None, Cookie(alias="refresh_token")] = None,
) -> str | None:
    return refresh_token
