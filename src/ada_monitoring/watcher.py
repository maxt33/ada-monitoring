"""POST /internal/validation/tick on an interval (ada-proactive style)."""

from __future__ import annotations

import asyncio
import logging
import os
import time

import httpx
import jwt
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger("ada_monitoring_watcher")


class WatcherSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    monitoring_url: str = "http://127.0.0.1:8098"
    monitoring_internal_jwt_secret: str = ""
    monitoring_internal_jwt_issuer: str = "ada-monitoring"
    validation_tick_seconds: int = 86400


def _mint_jwt(settings: WatcherSettings) -> str:
    secret = (
        os.getenv("MONITORING_INTERNAL_JWT_SECRET")
        or settings.monitoring_internal_jwt_secret
        or os.getenv("JWT_SECRET")
        or ""
    ).strip()
    if not secret:
        raise RuntimeError("MONITORING_INTERNAL_JWT_SECRET (or JWT_SECRET) required for watcher")
    issuer = (
        os.getenv("MONITORING_INTERNAL_JWT_ISSUER") or settings.monitoring_internal_jwt_issuer or "ada-monitoring"
    ).strip()
    now = int(time.time())
    payload = {"iss": issuer, "iat": now, "exp": now + 1800}
    return jwt.encode(payload, secret, algorithm="HS256")


async def post_tick(settings: WatcherSettings) -> dict:
    base = (
        os.getenv("MONITORING_URL") or os.getenv("MONITORING_API_URL") or settings.monitoring_url
    ).rstrip("/")
    token = _mint_jwt(settings)
    url = f"{base}/internal/validation/tick"
    async with httpx.AsyncClient(timeout=120.0) as client:
        resp = await client.post(url, headers={"Authorization": f"Bearer {token}"})
        resp.raise_for_status()
        return resp.json()


async def run_forever() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    settings = WatcherSettings()
    interval = max(60, int(os.getenv("VALIDATION_TICK_SECONDS", str(settings.validation_tick_seconds))))
    sched = AsyncIOScheduler()

    async def _job() -> None:
        try:
            out = await post_tick(settings)
            log.info("validation tick ok: %s", out)
        except Exception:
            log.exception("validation tick failed")

    sched.add_job(
        _job,
        "interval",
        seconds=interval,
        id="analysis_validation_check",
        max_instances=1,
        coalesce=True,
        misfire_grace_time=interval,
    )
    sched.start()
    log.info(
        "ada-monitoring-watcher: POST .../internal/validation/tick every %ss (rule id analysis_validation_check)",
        interval,
    )
    await asyncio.Event().wait()


def main() -> None:
    asyncio.run(run_forever())


if __name__ == "__main__":
    main()
