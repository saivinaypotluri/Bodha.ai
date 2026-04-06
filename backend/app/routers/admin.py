import uuid

from typing import Any

from fastapi import APIRouter, Body, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_admin
from app.models.db.topic import Topic
from app.models.db.topic_user_access import TopicUserAccess
from app.models.db.user import User
from app.repositories.config_repository import ConfigRepository
from app.repositories.topic_repository import TopicRepository
from app.utils.envelope import ok

router = APIRouter(prefix="/admin", tags=["admin"])


class TopicCreateBody(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class GrantBody(BaseModel):
    user_id: uuid.UUID


@router.get("/users")
async def admin_users(
    _: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(User).where(User.deleted_at.is_(None)))
    users = result.scalars().all()
    return ok([{"id": str(u.id), "email": u.email, "role": u.role} for u in users])


@router.post("/topics")
async def admin_create_topic(
    body: TopicCreateBody,
    user_id: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    t = Topic(name=body.name, created_by=user_id)
    repo = TopicRepository(db)
    await repo.create(t)
    await db.commit()
    return ok({"id": str(t.id)})


@router.post("/topics/{topic_id}/users")
async def admin_grant_topic(
    topic_id: uuid.UUID,
    body: GrantBody,
    admin_id: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    access = TopicUserAccess(topic_id=topic_id, user_id=body.user_id, granted_by=admin_id)
    db.add(access)
    await db.commit()
    return ok({"granted": True})


@router.get("/config")
async def admin_get_config(
    _: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    repo = ConfigRepository(db)
    return ok(await repo.get_all())


@router.patch("/config")
async def admin_patch_config(
    body: dict[str, Any] = Body(...),
    user_id: uuid.UUID = Depends(require_admin),
    db: AsyncSession = Depends(get_db),
):
    repo = ConfigRepository(db)
    for k, v in body.items():
        await repo.upsert(k, {"value": v}, updated_by=user_id)
    await db.commit()
    return ok(await repo.get_all())
