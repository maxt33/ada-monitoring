"""Analysis HTTP API (port 8098)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request, status

from ada_monitoring.auth import require_auth_if_configured
from ada_monitoring.schemas.analysis import (
    AnalysisDepth,
    AnalysisFocus,
    AnalysisRecord,
    AnalyzeRequest,
    ResolveFindingBody,
    TimeRange,
)
from ada_monitoring.services import analysis_service

router = APIRouter(tags=["analysis"])


def _pool(request: Request):
    return getattr(request.app.state, "pool", None)


def _settings(request: Request):
    return getattr(request.app.state, "settings")


@router.post("/projects/{slug}/analyze", status_code=status.HTTP_201_CREATED)
async def analyze_project(
    slug: str,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
    depth: AnalysisDepth | None = Query(
        default=None,
        description="When JSON body is omitted (cockpit), defaults to deep with last-7d window",
    ),
    body: AnalyzeRequest | None = Body(default=None),
) -> dict:
    pool = _pool(request)
    settings = _settings(request)
    if pool is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="MONITORING_DB_URL not configured",
        )
    if body is None:
        end = datetime.now(timezone.utc)
        body = AnalyzeRequest(
            time_range=TimeRange(start=end - timedelta(days=7), end=end),
            focus=AnalysisFocus.all,
            depth=depth or AnalysisDepth.deep,
        )
    if body.depth == AnalysisDepth.quick:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="depth=quick is handled by orchestrator; use standard or deep here",
        )
    out = await analysis_service.run_and_persist(pool, settings, slug, body)
    if out is None:
        raise HTTPException(status_code=500, detail="persist_failed")
    return {
        "analysis_id": str(out["analysis_id"]),
        "project_slug": slug,
        "depth": body.depth.value,
        "status": "complete",
        "cost_cents": out["cost_cents"],
        "confidence": out["confidence"],
        "weekly_digest": out["weekly_digest"],
    }


@router.get("/projects/{slug}/analyses/latest", response_model=AnalysisRecord)
async def latest_analysis(
    slug: str,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
) -> AnalysisRecord:
    pool = _pool(request)
    row = await analysis_service.fetch_latest_analysis(pool, slug)
    if row is None:
        raise HTTPException(status_code=404, detail="no_analysis")
    return row


@router.get("/projects/{slug}/analyses/{analysis_id}", response_model=AnalysisRecord)
async def get_analysis(
    slug: str,
    analysis_id: UUID,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
) -> AnalysisRecord:
    pool = _pool(request)
    row = await analysis_service.fetch_analysis_by_id(pool, slug, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="not_found")
    return row


@router.get("/projects/{slug}/findings/summary")
async def findings_summary(
    slug: str,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
) -> dict:
    pool = _pool(request)
    counts = await analysis_service.severity_summary(pool, slug)
    return {"project_slug": slug, "severity_counts": counts}


@router.get("/projects/{slug}/findings")
async def list_findings(
    slug: str,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
    severity: str | None = None,
    category: str | None = None,
    finding_status: Annotated[
        str | None,
        Query(alias="status", description="Filter by finding status"),
    ] = None,
    open_only: Annotated[
        bool | None,
        Query(alias="open", description="If true, only open findings"),
    ] = None,
) -> dict:
    pool = _pool(request)
    rows = await analysis_service.list_findings(
        pool,
        slug,
        severity=severity,
        category=category,
        status=finding_status,
        open_only=open_only,
    )
    return {"project_slug": slug, "findings": rows}


@router.post("/findings/{finding_ref}/resolve")
async def resolve_finding_route(
    finding_ref: str,
    request: Request,
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
    body: ResolveFindingBody | None = Body(default=None),
    project_slug: str | None = Query(default=None, description="Required when finding_ref is not a UUID"),
) -> dict:
    pool = _pool(request)
    b = body or ResolveFindingBody(status="resolved")
    st = b.status
    try:
        uid = UUID(finding_ref)
    except ValueError:
        if not project_slug:
            raise HTTPException(
                status_code=400,
                detail="project_slug query required when resolving non-UUID finding_ref",
            )
        n = await analysis_service.resolve_finding(pool, project_slug, finding_ref, b)
        if n == 0:
            raise HTTPException(status_code=404, detail="finding_not_found_or_already_closed")
        return {"ok": True, "updated": n}
    n = await analysis_service.resolve_finding_by_uuid(pool, uid, st)
    if n == 0:
        raise HTTPException(status_code=404, detail="finding_not_found_or_already_closed")
    return {"ok": True, "finding_id": str(uid), "status": st}


@router.get("/internal/default_time_range")
async def default_time_range(
    _: Annotated[dict | None, Depends(require_auth_if_configured())],
) -> dict:
    end = datetime.now(timezone.utc)
    start = end - timedelta(days=7)
    return {"start": start.isoformat(), "end": end.isoformat()}
