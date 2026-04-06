import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_id, get_db, require_topic_access
from app.core.redis_util import get_redis
from app.utils.envelope import ok

router = APIRouter(tags=["leaderboard"])


@router.get("/topics/{topic_id}/leaderboard")
async def topic_leaderboard(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    user_id: uuid.UUID = Depends(get_current_user_id),
):
    r = get_redis()
    zkey = f"lms:leaderboard:topic:{topic_id}"
    top = await r.zrevrange(zkey, 0, 9, withscores=True)
    rank = await r.zrevrank(zkey, str(user_id))
    score = await r.zscore(zkey, str(user_id))
    return ok(
        {
            "top": [{"user_id": uid, "score": float(s)} for uid, s in top],
            "you": {"rank": (rank + 1) if rank is not None else None, "score": float(score) if score else 0.0},
        }
    )


@router.get("/topics/{topic_id}/leaderboard/db")
async def topic_leaderboard_db(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    from sqlalchemy import func, select

    from app.models.db.leaderboard_event import LeaderboardEvent

    q = (
        select(LeaderboardEvent.user_id, func.sum(LeaderboardEvent.score_delta).label("total"))
        .where(LeaderboardEvent.topic_id == topic_id)
        .group_by(LeaderboardEvent.user_id)
        .order_by(func.sum(LeaderboardEvent.score_delta).desc())
        .limit(10)
    )
    rows = (await db.execute(q)).all()
    return ok([{"user_id": str(r[0]), "score": float(r[1])} for r in rows])
