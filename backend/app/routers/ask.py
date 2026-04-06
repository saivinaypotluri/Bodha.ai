import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_topic_access
from app.repositories.topic_repository import TopicRepository
from app.services import rag_service
from app.utils.envelope import ok

router = APIRouter(tags=["ask"])


class AskBody(BaseModel):
    messages: list[dict[str, str]] = Field(default_factory=list)
    question: str = Field(min_length=1, max_length=8000)


@router.post("/topics/{topic_id}/ask")
async def ask_topic(
    topic_id: uuid.UUID,
    body: AskBody,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = TopicRepository(db)
    topic = await repo.get(topic_id)
    if not topic:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Topic not found")
    result = await rag_service.ask_in_topic(
        db, topic_id, topic.name, body.question, body.messages
    )
    return ok(result)
