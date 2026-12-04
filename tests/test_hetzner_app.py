from fastapi.testclient import TestClient

from api.hetzner import app
from src import visible_cdn


client = TestClient(app)


def test_combined_api_health_route() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_combined_api_includes_auxiliary_routes() -> None:
    # Cron handlers reject unauthenticated requests before doing any work;
    # visible-page handlers return validation errors when query parameters are absent.
    for path in (
        "/api/cron/market-snapshot",
        "/api/cron/market-intraday",
        "/api/cron/market-instruments",
    ):
        assert client.get(path).status_code in (401, 503)

    assert client.get(visible_cdn.PATH).status_code == 422
    assert client.get(visible_cdn.SNAPSHOT_PATH).status_code == 422
