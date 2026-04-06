import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_id, get_db
from app.models.db.award import Award
from app.utils.envelope import ok

router = APIRouter(prefix="/awards", tags=["awards"])


@router.get("")
async def list_awards(
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(select(Award).where(Award.user_id == user_id))
    rows = result.scalars().all()
    return ok(
        [
            {
                "id": str(a.id),
                "type": a.award_type,
                "topic_id": str(a.topic_id) if a.topic_id else None,
                "earned_at": a.earned_at.isoformat(),
            }
            for a in rows
        ]
    )
