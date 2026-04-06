import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_topic_access
from app.repositories.config_repository import ConfigRepository
from app.services import retrieval_service
from app.utils.envelope import ok

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
async def search_topic(
    topic_id: uuid.UUID = Query(...),
    q: str = Query(..., min_length=1, max_length=500),
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    cfg = ConfigRepository(db)
    top_k = int(await cfg.get_value("retrieval_top_k", 5))
    chunks = await retrieval_service.hybrid_retrieve(db, topic_id, q, top_k)
    return ok(
        [
            {
                "chunk_id": str(c.id),
                "resource": name,
                "snippet": c.chunk_text[:400],
            }
            for c, name in chunks
        ]
    )
