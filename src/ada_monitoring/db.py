"""asyncpg pool for ada-monitoring."""

from __future__ import annotations

import logging
from pathlib import Path

import asyncpg

from ada_monitoring.config import Settings

logger = logging.getLogger(__name__)
_pool: asyncpg.Pool | None = None


def _normalize_asyncpg_url(url: str) -> str:
    u = url.strip()
    if u.startswith("postgresql+asyncpg://"):
        u = "postgresql://" + u.removeprefix("postgresql+asyncpg://")
    return u


async def _apply_migrations(pool: asyncpg.Pool) -> None:
    root = Path(__file__).resolve().parents[2] / "migrations"
    if not root.is_dir():
        return
    paths = sorted(root.glob("*.sql"))
    if not paths:
        return
    async with pool.acquire() as conn:
        for p in paths:
            sql = p.read_text()
            await conn.execute(sql)
    logger.info("applied %s migration file(s)", len(paths))


async def init_pool(settings: Settings) -> asyncpg.Pool | None:
    global _pool
    if _pool is not None:
        return _pool
    dsn = (settings.monitoring_db_url or "").strip()
    if not dsn:
        logger.warning("MONITORING_DB_URL unset — persistence disabled")
        return None
    _pool = await asyncpg.create_pool(_normalize_asyncpg_url(dsn), min_size=1, max_size=8)
    await _apply_migrations(_pool)
    logger.info("ada-monitoring db pool ready")
    return _pool


async def close_pool() -> None:
    global _pool
    if _pool is not None:
        await _pool.close()
        _pool = None


def get_pool() -> asyncpg.Pool:
    if _pool is None:
        raise RuntimeError("DB pool not initialized")
    return _pool
