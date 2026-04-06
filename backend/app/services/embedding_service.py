import hashlib
import math
from typing import Sequence

import google.generativeai as genai

from app.core.config import get_settings


def _deterministic_embedding(text: str, dim: int = 3072) -> list[float]:
    seed = hashlib.sha256(text.encode()).digest()
    out: list[float] = []
    for i in range(dim):
        h = hashlib.sha256(seed + i.to_bytes(4, "big")).digest()
        v = int.from_bytes(h[:4], "big") / (2**32) * 2 - 1
        out.append(v)
    n = math.sqrt(sum(x * x for x in out)) or 1.0
    return [x / n for x in out]


def embed_document_text(text: str) -> list[float]:
    settings = get_settings()
    prefixed = f"task:retrieval document\n\n{text}"
    if not settings.gemini_api_key:
        return _deterministic_embedding(prefixed)
    genai.configure(api_key=settings.gemini_api_key)
    try:
        res = genai.embed_content(
            model="models/text-embedding-004",
            content=prefixed,
            task_type="retrieval_document",
        )
        vec = res.get("embedding")
        if isinstance(vec, list) and len(vec) == 3072:
            return [float(x) for x in vec]
        if isinstance(vec, list) and len(vec) < 3072:
            return (vec + [0.0] * 3072)[:3072]
        if isinstance(vec, list) and len(vec) > 3072:
            return [float(x) for x in vec[:3072]]
    except Exception:
        pass
    return _deterministic_embedding(prefixed)


def embed_query_text(text: str) -> list[float]:
    settings = get_settings()
    prefixed = f"task:retrieval query\n\n{text}"
    if not settings.gemini_api_key:
        return _deterministic_embedding(prefixed)
    genai.configure(api_key=settings.gemini_api_key)
    try:
        res = genai.embed_content(
            model="models/text-embedding-004",
            content=prefixed,
            task_type="retrieval_query",
        )
        vec = res.get("embedding")
        if isinstance(vec, list):
            if len(vec) == 3072:
                return [float(x) for x in vec]
            if len(vec) < 3072:
                return ([float(x) for x in vec] + [0.0] * 3072)[:3072]
            return [float(x) for x in vec[:3072]]
    except Exception:
        pass
    return _deterministic_embedding(prefixed)


def batch_embed(chunks: Sequence[str]) -> list[list[float]]:
    return [embed_document_text(c) for c in chunks]
