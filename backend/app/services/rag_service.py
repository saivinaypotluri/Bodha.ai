import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.repositories.config_repository import ConfigRepository
from app.services import llm_service
from app.services.retrieval_service import hybrid_retrieve


async def ask_in_topic(
    session: AsyncSession,
    topic_id: uuid.UUID,
    topic_name: str,
    question: str,
    history: list[dict[str, str]],
) -> dict[str, Any]:
    cfg = ConfigRepository(session)
    top_k = int(await cfg.get_value("retrieval_top_k", 5))
    chunks = await hybrid_retrieve(session, topic_id, question, top_k)
    if not chunks:
        return {
            "answer": "This topic's resources don't cover that yet. Try uploading a relevant source or rephrase.",
            "citations": [],
            "out_of_scope": True,
        }

    context_blocks = []
    citations: list[str] = []
    for ch, res_name in chunks:
        context_blocks.append(f"Source: {res_name}\n{ch.chunk_text}")
        if res_name not in citations:
            citations.append(res_name)
    context = "\n\n---\n\n".join(context_blocks)
    q = llm_service.sanitize_user_text(question)
    hist = "\n".join(f"{m['role']}: {m['content']}" for m in history[-8:])
    system = (
        f"You are a tutor for the topic '{topic_name}'. Answer only using the provided context. "
        "If the question cannot be answered from the context, say so explicitly. "
        "Do not use external knowledge. Respond with JSON: "
        '{"answer": string, "out_of_scope": boolean}'
    )
    user = f"Context:\n{context}\n\nConversation:\n{hist}\n\nQuestion: {q}"
    try:
        data = await llm_service.complete_json_prompt(system, user)
        if data.get("fallback"):
            return {
                "answer": "Here is what the materials suggest (offline mode): "
                + context[:1200]
                + "...",
                "citations": citations,
                "out_of_scope": False,
            }
        return {
            "answer": str(data.get("answer", "")),
            "citations": citations,
            "out_of_scope": bool(data.get("out_of_scope", False)),
        }
    except Exception:
        return {
            "answer": "Could not generate an answer right now. Please retry.",
            "citations": citations,
            "out_of_scope": False,
        }
