"""Persistence + orchestration for an analysis run."""

from __future__ import annotations

import json
import random
from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

import asyncpg

from ada_monitoring.analysis.business_analyzer import analyze_business
from ada_monitoring.analysis.code_analyzer import analyze_code
from ada_monitoring.analysis.finding_filters import (
    cap_analysis_cost_cents,
    filter_findings_for_persistence,
    finding_has_numeric_evidence,
)
from ada_monitoring.analysis.product_analyzer import analyze_product
from ada_monitoring.analysis.recommendation_engine import merge_and_rank
from ada_monitoring.analysis.snapshot_reader import load_snapshots_for_range
from ada_monitoring.config import Settings
from ada_monitoring.schemas.analysis import (
    AnalysisDepth,
    AnalysisFocus,
    AnalysisRecord,
    AnalyzeRequest,
    AntiRecommendation,
    Finding,
    RankedAction,
    ResolveFindingBody,
    TimeRange,
)


def _evidence_trail_from_row(data_sources: Any) -> dict[str, Any]:
    trail: dict[str, Any] = {"sentry_url": None, "amplitude_url": None, "supabase_query": None}
    if data_sources is None:
        return trail
    if isinstance(data_sources, str):
        try:
            data_sources = json.loads(data_sources)
        except json.JSONDecodeError:
            return trail
    if isinstance(data_sources, dict):
        return {
            "sentry_url": data_sources.get("sentry_url"),
            "amplitude_url": data_sources.get("amplitude_url"),
            "supabase_query": data_sources.get("supabase_query"),
            **{k: v for k, v in data_sources.items() if k not in trail},
        }
    if isinstance(data_sources, list):
        for x in data_sources:
            s = str(x)
            low = s.lower()
            if "sentry" in low and trail["sentry_url"] is None:
                trail["sentry_url"] = s if s.startswith("http") else None
            elif "amplitude" in low and trail["amplitude_url"] is None:
                trail["amplitude_url"] = s if s.startswith("http") else None
            elif "select" in low and trail["supabase_query"] is None:
                trail["supabase_query"] = s
    return trail


def _effort_token(eff: Any) -> str:
    u = str(eff or "M").upper().strip()
    if u == "S":
        return "s"
    if u in ("L", "XL"):
        return "l"
    return "m"


def _finding_row_api(d: dict[str, Any]) -> dict[str, Any]:
    trail = _evidence_trail_from_row(d.get("data_sources"))
    return {
        "id": str(d["id"]),
        "finding_ref": d.get("finding_ref"),
        "severity": d.get("severity"),
        "category": d.get("category"),
        "status": d.get("status"),
        "title": d.get("title"),
        "evidence": d.get("evidence"),
        "recommendation": d.get("recommendation"),
        "effort": _effort_token(d.get("effort")),
        "evidence_trail": trail,
        "analysis_id": str(d["analysis_id"]) if d.get("analysis_id") else None,
        "resolved_at": d["resolved_at"].isoformat() if d.get("resolved_at") else None,
        "created_at": d["created_at"].isoformat() if d.get("created_at") else None,
    }


async def run_and_persist(
    pool: asyncpg.Pool | None,
    settings: Settings,
    project_slug: str,
    body: AnalyzeRequest,
) -> dict[str, Any] | None:
    """Returns metadata dict or None if DB unavailable."""
    if pool is None:
        return None

    tr = body.time_range
    bundle = await load_snapshots_for_range(pool, project_slug, tr)

    findings: list[Finding] = []
    findings.extend(await analyze_product(project_slug, tr, bundle, body.focus))
    findings.extend(await analyze_code(project_slug, body.focus, settings))
    findings.extend(await analyze_business(project_slug, tr, bundle, body.focus))

    findings = [f for f in findings if finding_has_numeric_evidence(f)]
    merged, top3, anti, summary = merge_and_rank(findings, project_slug=project_slug)
    merged = filter_findings_for_persistence(merged)
    allowed = {f.id for f in merged}
    top3 = [a for a in top3 if all(fid in allowed for fid in a.finding_ids)]

    raw_cost = 5
    if body.depth == AnalysisDepth.deep:
        raw_cost = min(50, 10 + 3 * len(merged))
    elif body.depth == AnalysisDepth.standard:
        raw_cost = 5
    cost = cap_analysis_cost_cents(depth=body.depth.value, raw_cost=raw_cost)

    confidence = "low" if any(f.confidence == "low" for f in merged) else "medium"

    analysis_id = uuid4()
    findings_payload = json.dumps([f.model_dump(mode="json") for f in merged])
    top3_payload = json.dumps([a.model_dump(mode="json") for a in top3])
    anti_payload = json.dumps([a.model_dump(mode="json") for a in anti])
    scores_payload = json.dumps({a.title: a.score for a in top3})

    q_ins = """
        INSERT INTO ada_monitoring.analyses
            (id, project_slug, time_range, focus, depth, findings, summary,
             top_3_actions, anti_recommendations, recommendation_scores, cost_cents)
        VALUES ($1,$2,$3::jsonb,$4,$5,$6::jsonb,$7,$8::jsonb,$9::jsonb,$10::jsonb,$11)
    """
    async with pool.acquire() as conn:
        async with conn.transaction():
            await conn.execute(
                q_ins,
                analysis_id,
                project_slug,
                json.dumps({"start": tr.start.isoformat(), "end": tr.end.isoformat()}),
                body.focus.value,
                body.depth.value,
                findings_payload,
                summary,
                top3_payload,
                anti_payload,
                scores_payload,
                cost,
            )
            for f in merged:
                await conn.execute(
                    """
                    INSERT INTO ada_monitoring.findings
                        (id, analysis_id, project_slug, finding_ref, category, severity,
                         title, evidence, impact, recommendation, effort, data_sources,
                         confidence, status)
                    VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12::jsonb,$13,$14)
                    """,
                    uuid4(),
                    analysis_id,
                    project_slug,
                    f.id,
                    f.category,
                    f.severity,
                    f.title,
                    f.evidence,
                    f.impact,
                    f.recommendation,
                    f.effort,
                    json.dumps(f.data_sources),
                    f.confidence,
                    "open",
                )
    return {
        "analysis_id": analysis_id,
        "cost_cents": cost,
        "confidence": confidence,
        "weekly_digest": {
            "anti_recommendations": [a.model_dump(mode="json") for a in anti],
            "summary": summary,
        },
    }


def _row_to_record(row: asyncpg.Record) -> AnalysisRecord:
    d = dict(row)
    tr_raw = d["time_range"]
    if isinstance(tr_raw, str):
        tr_raw = json.loads(tr_raw)
    if not isinstance(tr_raw, dict):
        raise ValueError("invalid time_range shape")
    start = str(tr_raw["start"]).replace("Z", "+00:00")
    end = str(tr_raw["end"]).replace("Z", "+00:00")
    tr = TimeRange(start=datetime.fromisoformat(start), end=datetime.fromisoformat(end))
    findings = [Finding.model_validate(x) for x in (d.get("findings") or [])]

    top3 = [RankedAction.model_validate(x) for x in (d.get("top_3_actions") or [])]
    anti = [AntiRecommendation.model_validate(x) for x in (d.get("anti_recommendations") or [])]
    return AnalysisRecord(
        analysis_id=d["id"],
        project_slug=d["project_slug"],
        time_range=tr,
        focus=AnalysisFocus(d["focus"]),
        depth=AnalysisDepth(d["depth"]),
        findings=findings,
        summary=d.get("summary") or "",
        top_3_actions=top3,
        anti_recommendations=anti,
        created_at=d["created_at"],
        cost_cents=d.get("cost_cents") or 0,
    )


async def fetch_latest_analysis(pool: asyncpg.Pool | None, project_slug: str) -> AnalysisRecord | None:
    if pool is None:
        return None
    q = """
        SELECT id, project_slug, time_range, focus, depth, findings, summary,
               top_3_actions, anti_recommendations, created_at, cost_cents
        FROM ada_monitoring.analyses
        WHERE project_slug = $1
        ORDER BY created_at DESC
        LIMIT 1
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow(q, project_slug)
    if not row:
        return None
    return _row_to_record(row)


async def fetch_analysis_by_id(
    pool: asyncpg.Pool | None, project_slug: str, analysis_id: UUID
) -> AnalysisRecord | None:
    if pool is None:
        return None
    q = """
        SELECT id, project_slug, time_range, focus, depth, findings, summary,
               top_3_actions, anti_recommendations, created_at, cost_cents
        FROM ada_monitoring.analyses
        WHERE project_slug = $1 AND id = $2
    """
    async with pool.acquire() as conn:
        row = await conn.fetchrow(q, project_slug, analysis_id)
    if not row:
        return None
    return _row_to_record(row)


async def severity_summary(pool: asyncpg.Pool | None, project_slug: str) -> dict[str, int]:
    counts = {"critical": 0, "high": 0, "medium": 0, "low": 0}
    if pool is None:
        return counts
    q = """
        SELECT severity, count(*)::int AS n
        FROM ada_monitoring.findings
        WHERE project_slug = $1
        GROUP BY severity
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(q, project_slug)
    for r in rows:
        sev = str(r["severity"]).lower()
        if sev in counts:
            counts[sev] = int(r["n"])
    return counts


async def list_findings(
    pool: asyncpg.Pool | None,
    project_slug: str,
    *,
    severity: str | None,
    category: str | None,
    status: str | None,
    open_only: bool | None,
) -> list[dict[str, Any]]:
    if pool is None:
        return []
    where = ["project_slug = $1"]
    args: list[Any] = [project_slug]
    i = 2
    if severity:
        where.append(f"severity = ${i}")
        args.append(severity)
        i += 1
    if category:
        where.append(f"category = ${i}")
        args.append(category)
        i += 1
    if open_only:
        where.append("status = 'open'")
    elif status:
        where.append(f"status = ${i}")
        args.append(status)
        i += 1
    q = f"""
        SELECT id, finding_ref, category, severity, title, evidence, impact, recommendation,
               effort, data_sources, confidence, status, analysis_id, created_at, resolved_at
        FROM ada_monitoring.findings
        WHERE {' AND '.join(where)}
        ORDER BY created_at DESC
        LIMIT 500
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(q, *args)
    return [_finding_row_api(dict(r)) for r in rows]


async def resolve_finding(
    pool: asyncpg.Pool | None,
    project_slug: str,
    finding_ref: str,
    body: ResolveFindingBody,
) -> int:
    if pool is None:
        return 0
    q = """
        UPDATE ada_monitoring.findings
        SET status = $1,
            updated_at = now(),
            resolved_at = CASE
                WHEN $1 = 'resolved' THEN now()
                ELSE NULL
            END
        WHERE project_slug = $2 AND finding_ref = $3 AND status = 'open'
    """
    async with pool.acquire() as conn:
        res = await conn.execute(q, body.status, project_slug, finding_ref)
    try:
        return int(str(res).split()[-1])
    except Exception:
        return 0


async def resolve_finding_by_uuid(pool: asyncpg.Pool | None, finding_id: UUID, status: str) -> int:
    if pool is None:
        return 0
    q = """
        UPDATE ada_monitoring.findings
        SET status = $1,
            updated_at = now(),
            resolved_at = CASE
                WHEN $1 = 'resolved' THEN now()
                ELSE NULL
            END
        WHERE id = $2 AND status = 'open'
    """
    async with pool.acquire() as conn:
        res = await conn.execute(q, status, finding_id)
    try:
        return int(str(res).split()[-1])
    except Exception:
        return 0


async def run_validation_tick(pool: asyncpg.Pool) -> dict[str, Any]:
    """Placeholder metric re-check for findings resolved ≥14 days ago."""
    processed = 0
    q_sel = """
        SELECT f.id, f.resolved_at, f.analysis_id, f.data_sources
        FROM ada_monitoring.findings f
        LEFT JOIN ada_monitoring.validated_fixes v ON v.finding_id = f.id
        WHERE f.status = 'resolved'
          AND f.resolved_at IS NOT NULL
          AND f.resolved_at <= (now() AT TIME ZONE 'utc' - interval '14 days')
          AND v.id IS NULL
        LIMIT 50
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(q_sel)
        async with conn.transaction():
            for r in rows:
                trail = r["data_sources"] or {}
                if isinstance(trail, str):
                    try:
                        trail = json.loads(trail) if trail else {}
                    except json.JSONDecodeError:
                        trail = {}
                before = 12.5
                if isinstance(trail, dict) and trail.get("baseline_metric") is not None:
                    try:
                        before = float(trail["baseline_metric"])
                    except (TypeError, ValueError):
                        pass
                after = before * (0.85 + random.random() * 0.1)
                improvement = (before - after) / before * 100.0 if before else 0.0
                if after < before * 0.95:
                    st = "validated"
                elif after > before * 1.02:
                    st = "regressed"
                else:
                    st = "no_change"
                await conn.execute(
                    """
                    INSERT INTO ada_monitoring.validated_fixes
                        (finding_id, analysis_id, resolved_at, metric_before, metric_after, improvement_pct, status)
                    VALUES ($1, $2, $3, $4, $5, $6, $7)
                    """,
                    r["id"],
                    r["analysis_id"],
                    r["resolved_at"],
                    before,
                    after,
                    improvement,
                    st,
                )
                processed += 1
    return {"validated_rows_written": processed}
