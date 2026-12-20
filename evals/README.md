# Bodha.ai Evaluation Suite (`evals/`)

Lightweight, **offline-first** checks verifying Bodha.ai's retrieval, fallback, sanitization, chunking, and per-topic isolation invariants—no Gemini/Hugging Face API keys or live database required.

## Run
From the repository root (with your backend venv active):
```bash
python evals/run_evals.py        # offline checks (no API keys required)
python evals/deepeval_rag.py     # DeepEval RAG metrics (requires .[observability] & OPENAI_API_KEY)
```

## What It Tests
| Suite | Target | What It Guarantees |
|---|---|---|
| `rrf` | `retrieval_service.reciprocal_rank_fusion` | Consensus ranking, single-list preservation, empty input safety |
| `sanitize` | `llm_service.sanitize_user_text` | Normal prompt preservation, null/control-char stripping, injection input handling |
| `embedding` | `embedding_service._deterministic_embedding` | Exact `3072`-dim output, deterministic vectors, distinct texts produce distinct vectors |
| `chunking` | `ingestion_service.chunk_text` | Multi-chunk splitting with overlap on long text, single chunk on short text, empty-input safety |
| `isolation` | `routers/ask.py`, `retrieval_service.py`, `core/dependencies.py` | Static check that `require_topic_access`, `TopicUserAccess`, and `topic_id` scoping are wired in |

> **Tip:** After verifying exact function signatures on your machine (especially `reciprocal_rank_fusion`), commit the actual terminal summary output into `bodha-ai/README.md` under **Evaluation Suite**.
