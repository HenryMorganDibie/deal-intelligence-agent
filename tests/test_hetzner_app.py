from fastapi.testclient import TestClient

from api.hetzner import app
from src import visible_cdn


client = TestClient(app)


def test_combined_api_health_route() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_combined_api_includes_auxiliary_routes() -> None:
    paths = {route.path for route in app.routes}
    assert "/api/cron/market-snapshot" in paths
    assert "/api/cron/market-intraday" in paths
    assert "/api/cron/market-instruments" in paths
    assert visible_cdn.PATH in paths
    assert visible_cdn.SNAPSHOT_PATH in paths
