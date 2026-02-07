import pytest


@pytest.mark.asyncio
async def test_health(client):
    response = await client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["version"] == "0.1.0"


@pytest.mark.asyncio
async def test_ready_without_db(client):
    """GET /ready may return 503 without a running database — that is expected."""
    response = await client.get("/ready")
    # Without a live DB this will be 503; with one it will be 200.
    assert response.status_code in (200, 503)
