"""Offline evaluation harness for Bodha.ai (Bodha LMS).

Runs deterministic checks against Bodha.ai's real backend modules without
requiring external Gemini / Hugging Face API keys or live Postgres/Redis.

Usage (from repo root):
    python evals/run_evals.py
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = REPO_ROOT / "backend"
TEST_CASES_PATH = Path(__file__).resolve().parent / "test_cases.json"

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


def record(results: list[tuple[str, str, str]], name: str, passed: bool, detail: str) -> None:
    status = "PASS" if passed else "FAIL"
    results.append((status, name, detail))


def eval_rrf(cases: list[dict[str, Any]], results: list[tuple[str, str, str]]) -> None:
    from app.services.retrieval_service import reciprocal_rank_fusion

    for case in cases:
        name = f"rrf::{case['name']}"
        out = reciprocal_rank_fusion([case["semantic_ids"], case["lexical_ids"]])
        if case["expected_top"] is None:
            record(results, name, out == [], f"got len={len(out)}")
        else:
            top = out[0] if out else None
            record(results, name, top == case["expected_top"], f"top={top!r}, expected={case['expected_top']!r}")


def eval_sanitization(cases: list[dict[str, Any]], results: list[tuple[str, str, str]]) -> None:
    from app.services.llm_service import sanitize_user_text

    for case in cases:
        name = f"sanitize::{case['name']}"
        cleaned = sanitize_user_text(case["input"])
        ok = isinstance(cleaned, str)
        notes = [f"len={len(cleaned)}"]
        if case.get("must_contain"):
            hit = case["must_contain"] in cleaned
            ok = ok and hit
            notes.append(f"contains_expected={hit}")
        for forbidden in case.get("must_not_contain", []):
            absent = forbidden.lower() not in cleaned.lower()
            ok = ok and absent
            notes.append(f"stripped({forbidden})={absent}")
        record(results, name, ok, ", ".join(notes))


def eval_embedding_fallback(cases: list[dict[str, Any]], results: list[tuple[str, str, str]]) -> None:
    from app.services.embedding_service import _deterministic_embedding

    for case in cases:
        name = f"embedding::{case['name']}"
        v1 = _deterministic_embedding(case["text_a"])
        v2 = _deterministic_embedding(case["text_a"])
        v3 = _deterministic_embedding(case["text_b"])
        dim_ok = len(v1) == case["expected_dim"]
        det_ok = v1 == v2
        diff_ok = v1 != v3
        norm = math.sqrt(sum(x * x for x in v1))
        norm_ok = abs(norm - 1.0) < 1e-6
        record(
            results,
            name,
            dim_ok and det_ok and diff_ok and norm_ok,
            f"dim={len(v1)}, norm={norm:.6f}, deterministic={det_ok}, distinct={diff_ok}",
        )


def eval_chunking(cases: list[dict[str, Any]], results: list[tuple[str, str, str]]) -> None:
    from app.services.ingestion_service import chunk_text

    for case in cases:
        name = f"chunking::{case['name']}"
        text = case.get("text")
        if text is None:
            text = " ".join(f"token{i}" for i in range(case["word_count"]))
        chunks = chunk_text(text, max_tokens=case["max_tokens"], overlap=case["overlap"])
        if text == "":
            ok = isinstance(chunks, list) and len(chunks) <= 1
            record(results, name, ok, f"chunks={len(chunks)}")
        elif case.get("word_count", 0) > case["max_tokens"]:
            ok = len(chunks) >= 2
            record(results, name, ok, f"chunks={len(chunks)} (expected >=2)")
        else:
            ok = len(chunks) == 1
            record(results, name, ok, f"chunks={len(chunks)} (expected 1)")


def eval_static_isolation(results: list[tuple[str, str, str]]) -> None:
    targets = {
        "ask_router_rbac": BACKEND_DIR / "app" / "routers" / "ask.py",
        "retrieval_topic_scope": BACKEND_DIR / "app" / "services" / "retrieval_service.py",
        "deps_topic_access": BACKEND_DIR / "app" / "core" / "dependencies.py",
    }
    for label, path in targets.items():
        if not path.exists():
            record(results, f"isolation::{label}", False, f"Missing file: {path.relative_to(REPO_ROOT)}")
            continue
        content = path.read_text(encoding="utf-8")
        if label == "ask_router_rbac":
            ok = "require_topic_access" in content
            record(results, f"isolation::{label}", ok, "require_topic_access enforced in ask router")
        elif label == "retrieval_topic_scope":
            ok = "topic_id" in content
            record(results, f"isolation::{label}", ok, "topic_id scoped in hybrid_retrieve")
        elif label == "deps_topic_access":
            ok = "TopicUserAccess" in content and "require_admin" in content
            record(results, f"isolation::{label}", ok, "TopicUserAccess & require_admin defined")


def eval_observability_fail_open(results: list[tuple[str, str, str]]) -> None:
    from app.core.observability import trace_rag_ask

    emitted = trace_rag_ask(
        topic_id="00000000-0000-0000-0000-000000000000",
        topic_name="eval-topic",
        question="What is RAG?",
        retrieved_count=2,
        retrieval_ms=12.5,
        generation_ms=45.0,
        citations=["notes.pdf"],
        out_of_scope=False,
        fallback=True,
        answer_length=42,
    )
    record(
        results,
        "observability::langfuse_fail_open",
        emitted is False,
        "graceful no-op when Langfuse keys are unset",
    )


def main() -> int:
    data = json.loads(TEST_CASES_PATH.read_text(encoding="utf-8"))
    results: list[tuple[str, str, str]] = []

    eval_rrf(data["rrf_cases"], results)
    eval_sanitization(data["sanitization_cases"], results)
    eval_embedding_fallback(data["embedding_cases"], results)
    eval_chunking(data["chunking_cases"], results)
    eval_static_isolation(results)
    eval_observability_fail_open(results)

    print("\nBodha.ai Offline Evaluation Summary")
    print("=" * 72)
    passed = 0
    for status, name, detail in results:
        if status == "PASS":
            passed += 1
        print(f"[{status}] {name:<42} {detail}")
    print("=" * 72)
    print(f"Total: {passed}/{len(results)} passed\n")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
