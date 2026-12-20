"""Optional Langfuse observability for RAG retrieval and LLM generation.

Fails open when Langfuse keys or the ``langfuse`` package are not configured,
so local development, offline demos, and CI tests run without external calls.
"""

from __future__ import annotations

from typing import Any

from app.core.config import get_settings


def get_langfuse_client() -> Any | None:
    """Return a configured Langfuse client, or None if disabled/unavailable."""
    try:
        settings = get_settings()
    except Exception:
        return None
    if not settings.langfuse_public_key or not settings.langfuse_secret_key:
        return None
    try:
        from langfuse import Langfuse

        return Langfuse(
            public_key=settings.langfuse_public_key,
            secret_key=settings.langfuse_secret_key,
            host=settings.langfuse_host,
        )
    except Exception:
        return None


def trace_rag_ask(
    *,
    topic_id: str,
    topic_name: str,
    question: str,
    retrieved_count: int,
    retrieval_ms: float,
    generation_ms: float,
    citations: list[str],
    out_of_scope: bool,
    fallback: bool,
    answer_length: int,
) -> bool:
    """Emit a Langfuse trace with retrieval and generation spans.

    Returns True when an event was recorded, False when observability is disabled.
    """
    client = get_langfuse_client()
    if client is None:
        return False

    try:
        trace = client.trace(
            name="bodha-rag-ask",
            input={"question": question[:1000], "topic_id": topic_id, "topic_name": topic_name},
            output={
                "out_of_scope": out_of_scope,
                "citation_count": len(citations),
                "answer_length": answer_length,
            },
            metadata={"fallback": fallback, "citations": citations},
        )
        trace.span(
            name="hybrid_retrieve",
            input={"topic_id": topic_id},
            output={"retrieved_chunks": retrieved_count},
            metadata={"latency_ms": round(retrieval_ms, 2)},
        )
        trace.generation(
            name="rag_answer_generation",
            model="mistralai/Mistral-7B-Instruct-v0.3" if not fallback else "offline-fallback",
            metadata={
                "latency_ms": round(generation_ms, 2),
                "out_of_scope": out_of_scope,
                "citation_count": len(citations),
            },
        )
        client.flush()
        return True
    except Exception:
        return False
