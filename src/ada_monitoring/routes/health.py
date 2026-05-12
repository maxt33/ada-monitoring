"""Health check."""

from __future__ import annotations

from fastapi import APIRouter, Request

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(request: Request) -> dict:
    pool = getattr(request.app.state, "pool", None)
    db = "disabled"
    if pool is not None:
        try:
            async with pool.acquire() as conn:
                await conn.fetchval("SELECT 1")
            db = "ok"
        except Exception:
            db = "down"
    return {"status": "ok", "service": "ada-monitoring", "db": db}
