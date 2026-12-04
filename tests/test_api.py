from api.main import app
from api.main import health


def test_health_endpoint() -> None:
    assert any(getattr(route, "path", None) == "/health" for route in app.routes)
    assert health()["status"] == "ok"

