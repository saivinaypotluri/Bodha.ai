import json
import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_db, require_topic_access
from app.core.redis_util import get_redis
from app.repositories.config_repository import ConfigRepository
from app.repositories.topic_repository import TopicRepository
from app.services import llm_service, retrieval_service
from app.utils.envelope import ok

router = APIRouter(tags=["learn"])


class MiniQuizBody(BaseModel):
    answers: list[dict[str, str]]


@router.get("/topics/{topic_id}/learn/modules")
async def learn_modules(
    topic_id: uuid.UUID,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = TopicRepository(db)
    topic = await repo.get(topic_id)
    if not topic:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Topic not found")
    cfg = ConfigRepository(db)
    top_k = int(await cfg.get_value("retrieval_top_k", 5))
    chunks = await retrieval_service.hybrid_retrieve(db, topic_id, "course outline key ideas", top_k)
    context = "\n".join(c[0].chunk_text for c in chunks[:8])
    system = (
        "Return JSON only: {\"modules\": [{\"id\": string, \"title\": string}]} "
        "with 3 to 6 modules based on the context."
    )
    user = f"Topic: {topic.name}\nContext:\n{context[:12000]}"
    data = await llm_service.complete_json_prompt(system, user)
    modules = data.get("modules") if isinstance(data.get("modules"), list) else []
    if not modules:
        modules = [
            {"id": "mod-1", "title": "Introduction"},
            {"id": "mod-2", "title": "Core concepts"},
            {"id": "mod-3", "title": "Practice"},
        ]
    return ok([{"id": m["id"], "title": m.get("title", m["id"])} for m in modules if "id" in m])


@router.get("/topics/{topic_id}/learn/modules/{module_id}")
async def learn_module_content(
    topic_id: uuid.UUID,
    module_id: str,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    r = get_redis()
    cache_key = f"lms:learn:{topic_id}:{module_id}"
    cached = await r.get(cache_key)
    if cached:
        return ok(json.loads(cached))

    repo = TopicRepository(db)
    topic = await repo.get(topic_id)
    if not topic:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Topic not found")
    cfg = ConfigRepository(db)
    top_k = int(await cfg.get_value("retrieval_top_k", 5))
    chunks = await retrieval_service.hybrid_retrieve(
        db, topic_id, f"teach module {module_id} {topic.name}", top_k
    )
    context = "\n\n".join(f"[{n}]\n{c.chunk_text}" for c, n in chunks)
    system = (
        "Return JSON only: {\"content\": string, \"mini_quiz\": "
        "[{\"id\":\"q1\",\"question\":string},{\"id\":\"q2\",\"question\":string},{\"id\":\"q3\",\"question\":string}]}"
    )
    user = f"Module id: {module_id}. Topic: {topic.name}.\nContext:\n{context[:14000]}"
    data = await llm_service.complete_json_prompt(system, user)
    if data.get("fallback"):
        payload = {
            "content": context[:4000] or "No content yet.",
            "mini_quiz": [
                {"id": "q1", "question": "What is one key idea from this module?"},
                {"id": "q2", "question": "Name a term you remember."},
                {"id": "q3", "question": "How would you explain this to a friend?"},
            ],
        }
    else:
        payload = {
            "content": str(data.get("content", "")),
            "mini_quiz": data.get("mini_quiz")
            if isinstance(data.get("mini_quiz"), list)
            else [],
        }
    await r.setex(cache_key, 3600, json.dumps(payload))
    return ok(payload)


@router.post("/topics/{topic_id}/learn/modules/{module_id}/quiz")
async def learn_module_quiz(
    topic_id: uuid.UUID,
    module_id: str,
    body: MiniQuizBody,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    r = get_redis()
    cache_key = f"lms:learn:{topic_id}:{module_id}"
    raw = await r.get(cache_key)
    if not raw:
        from app.core.exceptions import ValidationAppError

        raise ValidationAppError("Open the module first")
    mod = json.loads(raw)
    system = "Return JSON only: {\"passed\": boolean} — pass if answers show understanding."
    user = f"Module quiz responses: {body.answers}\nContent summary: {mod.get('content','')[:2000]}"
    data = await llm_service.complete_json_prompt(system, user)
    passed = bool(data.get("passed", True))
    return ok({"passed": passed})
