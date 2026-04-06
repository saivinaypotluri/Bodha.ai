from app.utils.envelope import ok


def test_ok_envelope() -> None:
    assert ok({"x": 1}) == {"success": True, "data": {"x": 1}}
