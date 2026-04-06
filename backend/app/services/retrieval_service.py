import uuid
from collections import defaultdict

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db.resource import Resource
from app.models.db.resource_chunk import ResourceChunk
from app.services.embedding_service import embed_query_text


def reciprocal_rank_fusion(rank_lists: list[list[uuid.UUID]], k: int = 60) -> list[uuid.UUID]:
    scores: dict[uuid.UUID, float] = defaultdict(float)
    for ids in rank_lists:
        for rank, cid in enumerate(ids, start=1):
            scores[cid] += 1.0 / (k + rank)
    return sorted(scores.keys(), key=lambda x: scores[x], reverse=True)


async def hybrid_retrieve(
    session: AsyncSession,
    topic_id: uuid.UUID,
    query: str,
    top_k: int,
) -> list[tuple[ResourceChunk, str]]:
    q_emb = embed_query_text(query)

    vec_stmt = (
        select(ResourceChunk.id)
        .where(
            ResourceChunk.topic_id == topic_id,
            ResourceChunk.deleted_at.is_(None),
        )
        .order_by(ResourceChunk.embedding.cosine_distance(q_emb))
        .limit(top_k)
    )
    vres = await session.execute(vec_stmt)
    vec_ids = [r[0] for r in vres.all()]

    fts_stmt = (
        select(ResourceChunk.id)
        .where(
            ResourceChunk.topic_id == topic_id,
            ResourceChunk.deleted_at.is_(None),
            text(
                "to_tsvector('english', resource_chunks.chunk_text) @@ plainto_tsquery('english', :q)"
            ).bindparams(q=query),
        )
        .limit(top_k)
    )
    fres = await session.execute(fts_stmt)
    fts_ids = [r[0] for r in fres.all()]

    fused = reciprocal_rank_fusion([vec_ids, fts_ids])[:top_k]
    if not fused:
        return []

    chunks = (
        await session.execute(
            select(ResourceChunk, Resource.name)
            .join(Resource, Resource.id == ResourceChunk.resource_id)
            .where(
                ResourceChunk.id.in_(fused),
                Resource.deleted_at.is_(None),
            )
        )
    ).all()
    by_id = {c[0].id: (c[0], c[1]) for c in chunks}
    return [by_id[i] for i in fused if i in by_id]
