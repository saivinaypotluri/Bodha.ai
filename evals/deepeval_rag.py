"""DeepEval RAG quality evaluation suite for Bodha.ai.

Evaluates Faithfulness, Answer Relevancy, and Contextual Precision on
representative Ask-mode RAG test cases.

Requirements:
    pip install -e ".[observability]"
    export OPENAI_API_KEY=...

Usage:
    python evals/deepeval_rag.py
"""

from __future__ import annotations

import os
import sys


def main() -> int:
    try:
        from deepeval import evaluate
        from deepeval.metrics import (
            AnswerRelevancyMetric,
            ContextualPrecisionMetric,
            FaithfulnessMetric,
        )
        from deepeval.test_case import LLMTestCase
    except ImportError:
        print(
            "DeepEval is not installed. Run: pip install -e '.[observability]' inside backend/",
            file=sys.stderr,
        )
        return 1

    if not os.getenv("OPENAI_API_KEY"):
        print("OPENAI_API_KEY is required by DeepEval's default LLM judge.", file=sys.stderr)
        return 1

    test_cases = [
        LLMTestCase(
            input="How does Bodha.ai isolate RAG results across topics?",
            actual_output=(
                "Bodha.ai enforces per-topic access via require_topic_access and scopes "
                "hybrid_retrieve queries strictly by topic_id."
            ),
            expected_output=(
                "Access is checked with require_topic_access and retrieval is filtered by topic_id."
            ),
            retrieval_context=[
                "require_topic_access verifies TopicUserAccess for non-admin users.",
                "hybrid_retrieve filters ResourceChunk rows by ResourceChunk.topic_id == topic_id.",
            ],
        ),
        LLMTestCase(
            input="How are semantic and keyword search results combined?",
            actual_output=(
                "Bodha.ai runs pgvector cosine similarity and PostgreSQL full-text search, "
                "then combines them using Reciprocal Rank Fusion (RRF)."
            ),
            expected_output="pgvector cosine search and PostgreSQL FTS merged with Reciprocal Rank Fusion.",
            retrieval_context=[
                "reciprocal_rank_fusion merges vec_ids from pgvector cosine distance and fts_ids from plainto_tsquery."
            ],
        ),
    ]

    metrics = [
        FaithfulnessMetric(threshold=0.7),
        AnswerRelevancyMetric(threshold=0.7),
        ContextualPrecisionMetric(threshold=0.7),
    ]
    evaluate(test_cases=test_cases, metrics=metrics)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
