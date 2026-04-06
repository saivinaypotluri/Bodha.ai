import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_id, get_db
from app.models.db.pomodoro_log import PomodoroLog
from app.utils.envelope import ok

router = APIRouter(prefix="/pomodoro", tags=["pomodoro"])


class PomodoroBody(BaseModel):
    topic_id: uuid.UUID | None = None
    session_type: str = Field(pattern="^(focus|break)$")
    duration_minutes: int = Field(ge=1, le=180)


@router.post("/log")
async def log_pomodoro(
    body: PomodoroBody,
    user_id: uuid.UUID = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    log = PomodoroLog(
        user_id=user_id,
        topic_id=body.topic_id,
        session_type=body.session_type,
        duration_minutes=body.duration_minutes,
    )
    db.add(log)
    await db.commit()
    return ok({"id": str(log.id)})
