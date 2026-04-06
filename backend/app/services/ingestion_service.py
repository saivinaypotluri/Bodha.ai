import uuid
from pathlib import Path

import aiofiles
import filetype
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.db.resource import Resource
from app.models.db.resource_chunk import ResourceChunk
from app.repositories.config_repository import ConfigRepository
from app.repositories.resource_repository import ResourceRepository
from app.services import embedding_service


def chunk_text(text: str, max_tokens: int = 400, overlap: int = 50) -> list[str]:
    try:
        import tiktoken

        enc = tiktoken.get_encoding("cl100k_base")
        tokens = enc.encode(text)
        chunks: list[str] = []
        start = 0
        while start < len(tokens):
            end = min(start + max_tokens, len(tokens))
            piece = enc.decode(tokens[start:end])
            chunks.append(piece)
            if end == len(tokens):
                break
            start = end - overlap
            if start < 0:
                start = 0
        return [c for c in chunks if c.strip()]
    except Exception:
        size = 2000
        return [text[i : i + size] for i in range(0, len(text), size - overlap)] or [text]


async def ingest_resource_file(session: AsyncSession, resource_id: uuid.UUID) -> None:
    repo = ResourceRepository(session)
    res = await repo.get(resource_id)
    if not res:
        return
    settings = get_settings()
    base = Path(settings.upload_base_dir)
    full = base / res.file_path
    text = ""
    guess = filetype.guess(str(full))
    mime = guess.mime if guess else res.file_type
    if mime == "application/pdf":
        try:
            import fitz

            doc = fitz.open(full)
            text = "\n".join(page.get_text() for page in doc)
        except Exception:
            text = ""
    else:
        async with aiofiles.open(full, encoding="utf-8", errors="ignore") as f:
            text = await f.read()

    res.modality = "text" if mime and "text" in mime else (guess.extension or "document")
    if not text.strip():
        res.status = "failed"
        await session.commit()
        return

    parts = [f"{res.name}\n{p}" for p in chunk_text(text)]
    embeddings = embedding_service.batch_embed(parts)
    chunks: list[ResourceChunk] = []
    for i, (piece, emb) in enumerate(zip(parts, embeddings, strict=False)):
        chunks.append(
            ResourceChunk(
                resource_id=res.id,
                topic_id=res.topic_id,
                chunk_index=i,
                chunk_text=piece[:65000],
                embedding=emb,
            )
        )
    await repo.add_chunks(chunks)
    res.status = "ready"
    await session.commit()
