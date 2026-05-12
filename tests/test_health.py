from __future__ import annotations

from httpx import ASGITransport, AsyncClient

from ada_monitoring.main import create_app


async def test_health_ok_without_db():
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        r = await ac.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["db"] in ("disabled", "ok", "down")
