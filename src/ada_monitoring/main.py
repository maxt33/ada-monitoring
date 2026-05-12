"""Application entrypoint."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from ada_monitoring.config import clear_settings_cache, get_settings
from ada_monitoring.db import close_pool, init_pool
from ada_monitoring.routes.analyses import router as analyses_router
from ada_monitoring.routes.health import router as health_router
from ada_monitoring.routes.internal import router as internal_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    clear_settings_cache()
    settings = get_settings()
    app.state.settings = settings
    logging.basicConfig(level=getattr(logging, settings.monitoring_log_level.upper(), logging.INFO))
    app.state.pool = await init_pool(settings)
    yield
    await close_pool()
    clear_settings_cache()


def create_app() -> FastAPI:
    app = FastAPI(title="ada-monitoring", lifespan=lifespan)
    app.include_router(health_router)
    app.include_router(internal_router)
    app.include_router(analyses_router)
    return app


app = create_app()


def main() -> None:
    import uvicorn

    s = get_settings()
    uvicorn.run(
        "ada_monitoring.main:app",
        host="0.0.0.0",
        port=int(os.environ.get("MONITORING_PORT", s.monitoring_port)),
        reload=False,
    )


if __name__ == "__main__":
    main()
