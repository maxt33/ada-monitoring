"""Internal maintenance endpoints (watcher / orchestrator)."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ada_monitoring.auth import require_auth_if_configured
from ada_monitoring.services import analysis_service

router = APIRouter(prefix="/internal", tags=["internal"])


@router.post("/validation/tick")
async def validation_tick(
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
) -> dict:
    """14-day resolved finding validation (writes ada_monitoring.validated_fixes)."""
    pool = getattr(request.app.state, "pool", None)
    if pool is None:
        raise HTTPException(status_code=503, detail="database not configured")
    return await analysis_service.run_validation_tick(pool)
