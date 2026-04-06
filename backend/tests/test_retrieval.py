import uuid

from app.services.retrieval_service import reciprocal_rank_fusion


def test_rrf_orders_by_fused_score() -> None:
    a = uuid.uuid4()
    b = uuid.uuid4()
    c = uuid.uuid4()
    out = reciprocal_rank_fusion([[a, b], [b, c]])
    assert out[0] == b
