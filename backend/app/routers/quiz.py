import json
import uuid
from decimal import Decimal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.dependencies import get_current_user_id, get_db, require_topic_access
from app.core.redis_util import get_redis
from app.models.db.leaderboard_event import LeaderboardEvent
from app.models.db.quiz_answer import QuizAnswer
from app.models.db.quiz_session import QuizSession
from app.models.db.resource import Resource
from app.models.db.resource_chunk import ResourceChunk
from app.repositories.config_repository import ConfigRepository
from app.repositories.topic_repository import TopicRepository
from app.services import llm_service, retrieval_service
from app.utils.envelope import ok

router = APIRouter(tags=["quiz"])


class GenerateBody(BaseModel):
    difficulty: str = Field(pattern="^(beginner|intermediate|advanced)$")
    question_count: int = Field(ge=3, le=15)


class AnswerBody(BaseModel):
    question_id: str
    answer: str = Field(max_length=8000)


@router.post("/topics/{topic_id}/quiz/generate")
async def quiz_generate(
    topic_id: uuid.UUID,
    body: GenerateBody,
    user_id: uuid.UUID = Depends(get_current_user_id),
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    repo = TopicRepository(db)
    topic = await repo.get(topic_id)
    if not topic:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Topic not found")
    cfg = ConfigRepository(db)
    qmin = int(await cfg.get_value("quiz_min_questions", 3))
    qmax = int(await cfg.get_value("quiz_max_questions", 15))
    n = max(qmin, min(qmax, body.question_count))
    top_k = int(await cfg.get_value("retrieval_top_k", 5))
    chunks = await retrieval_service.hybrid_retrieve(db, topic_id, "exam questions", top_k)
    context = "\n\n".join(f"[{name}]\n{c.chunk_text}" for c, name in chunks)
    system = (
        f"Return JSON only: {{\"questions\":[{{\"id\":string,\"question\":string,\"correct_answer\":string,"
        f"\"chunk_id\":string|null}}]}} exactly {n} questions for {body.difficulty} difficulty from context only."
    )
    user = f"Topic: {topic.name}\nContext:\n{context[:12000]}"
    data = await llm_service.complete_json_prompt(system, user, max_tokens=4096)
    qs = data.get("questions") if isinstance(data.get("questions"), list) else []
    if len(qs) < n:
        for i in range(n - len(qs)):
            qs.append(
                {
                    "id": f"q-{i}",
                    "question": f"Sample question {i} about the topic?",
                    "correct_answer": "See materials.",
                    "chunk_id": None,
                }
            )
    qs = qs[:n]
    session = QuizSession(
        id=uuid.uuid4(),
        user_id=user_id,
        topic_id=topic_id,
        difficulty=body.difficulty,
        total_questions=n,
        score=0,
    )
    db.add(session)
    await db.flush()
    r = get_redis()
    public = [{"id": q["id"], "question": q["question"], "type": "short"} for q in qs]
    await r.setex(
        f"lms:quiz:{session.id}",
        3600,
        json.dumps({"questions": qs}),
    )
    await db.commit()
    return ok({"session_id": str(session.id), "questions": public})


@router.post("/topics/{topic_id}/quiz/sessions/{session_id}/answer")
async def quiz_answer(
    topic_id: uuid.UUID,
    session_id: uuid.UUID,
    body: AnswerBody,
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    sess = await db.get(QuizSession, session_id)
    if not sess or sess.topic_id != topic_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Session not found")
    r = get_redis()
    raw = await r.get(f"lms:quiz:{session_id}")
    if not raw:
        from app.core.exceptions import ValidationAppError

        raise ValidationAppError("Session expired")
    pack = json.loads(raw)
    qmap = {q["id"]: q for q in pack["questions"]}
    q = qmap.get(body.question_id)
    if not q:
        from app.core.exceptions import ValidationAppError

        raise ValidationAppError("Unknown question")
    correct = str(q.get("correct_answer", "")).strip().lower()
    given = body.answer.strip().lower()
    is_correct = correct in given or given in correct or given == correct
    chunk_id = q.get("chunk_id")
    cid: uuid.UUID | None = None
    citation: str | None = None
    if chunk_id:
        try:
            cid = uuid.UUID(str(chunk_id))
            ch = await db.get(ResourceChunk, cid)
            if ch:
                res = await db.get(Resource, ch.resource_id)
                citation = res.name if res else None
        except ValueError:
            cid = None
    ans = QuizAnswer(
        session_id=session_id,
        question_text=str(q.get("question", "")),
        user_answer=body.answer,
        correct_answer=str(q.get("correct_answer", "")),
        is_correct=is_correct,
        source_chunk_id=cid,
    )
    db.add(ans)
    await db.commit()
    return ok(
        {
            "is_correct": is_correct,
            "correct_answer": str(q.get("correct_answer", "")),
            "citation": citation,
        }
    )


@router.post("/topics/{topic_id}/quiz/sessions/{session_id}/complete")
async def quiz_complete(
    topic_id: uuid.UUID,
    session_id: uuid.UUID,
    user_id: uuid.UUID = Depends(get_current_user_id),
    _: uuid.UUID = Depends(require_topic_access),
    db: AsyncSession = Depends(get_db),
):
    sess = await db.get(QuizSession, session_id)
    if not sess or sess.topic_id != topic_id or sess.user_id != user_id:
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Session not found")
    result = await db.execute(select(QuizAnswer).where(QuizAnswer.session_id == session_id))
    answers = result.scalars().all()
    correct_n = sum(1 for a in answers if a.is_correct)
    score = int(round(100 * correct_n / max(len(answers), 1)))
    sess.score = score
    from datetime import UTC, datetime

    sess.completed_at = datetime.now(UTC)
    await db.commit()

    r = get_redis()
    await r.delete(f"lms:quiz:{session_id}")

    cfg = ConfigRepository(db)
    weights = await cfg.get_value("difficulty_score_weights", {"beginner": 1, "intermediate": 2, "advanced": 3})
    w = 1
    if isinstance(weights, dict):
        w = int(weights.get(sess.difficulty, 1))
    delta = Decimal(str(score * w / 10))
    db.add(
        LeaderboardEvent(
            user_id=user_id,
            topic_id=topic_id,
            score_delta=delta,
            reason="quiz_complete",
        )
    )
    await db.commit()

    zkey = f"lms:leaderboard:topic:{topic_id}"
    await r.zincrby(zkey, float(delta), str(user_id))

    if score >= 90:
        from app.models.db.award import Award

        db.add(Award(user_id=user_id, topic_id=topic_id, award_type="quiz_star"))
    await db.commit()

    return ok({"score": score})
