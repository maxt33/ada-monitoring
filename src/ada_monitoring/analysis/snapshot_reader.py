"""
Load Task 8 monitoring snapshots from ada_monitoring.monitoring_snapshots.

Expected payload keys (all optional; analyzers must tolerate absence):
  funnel.steps[]            — {name, count}
  funnel.drop_off_rates   — { "step_a->step_b": 0.35 }  (0–1)
  features.last_used_at   — { feature_key: ISO8601 }
  sessions.ttfa_seconds_p50 / sessions.by_platform.{web,mobile}.*
  users.power_actions_threshold / users.segment_counts
  retention.{d1,d7,d30}     — 0–1 ratios
  engagement.dau / engagement.mau
  cohorts[]                 — opaque summaries
  core_action_wow_change    — float delta week over week
  hourly_activity           — counts by UTC hour bucket

When no rows overlap the requested window, callers return structured gaps
with evidence explaining missing ingest — never fabricated metrics.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any

import asyncpg

from ada_monitoring.schemas.analysis import TimeRange


@dataclass
class SnapshotBundle:
    rows: list[dict[str, Any]]
    merged_payload: dict[str, Any]


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    out = dict(base)
    for k, v in overlay.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = v
    return out


async def load_snapshots_for_range(
    pool: asyncpg.Pool | None,
    project_slug: str,
    time_range: TimeRange,
) -> SnapshotBundle:
    if pool is None:
        return SnapshotBundle(rows=[], merged_payload={})

    q = """
        SELECT id, project_slug, period_start, period_end, source, payload, created_at
        FROM ada_monitoring.monitoring_snapshots
        WHERE project_slug = $1
          AND period_end >= $2
          AND period_start <= $3
        ORDER BY created_at DESC
        LIMIT 20
    """
    async with pool.acquire() as conn:
        rows = await conn.fetch(q, project_slug, time_range.start, time_range.end)

    dict_rows = [dict(r) for r in rows]
    merged: dict[str, Any] = {}
    for r in reversed(dict_rows):
        p = r.get("payload") or {}
        if isinstance(p, dict):
            merged = _deep_merge(merged, p)

    return SnapshotBundle(rows=dict_rows, merged_payload=merged)


def data_gap_evidence(
    project_slug: str,
    time_range: TimeRange,
    *,
    snapshot_count: int,
) -> str:
    if snapshot_count == 0:
        return (
            f"No monitoring_snapshots rows overlap window "
            f"[{time_range.start.isoformat()} .. {time_range.end.isoformat()}] "
            f"for project_slug={project_slug!r}. "
            "Task 8 ingest must populate ada_monitoring.monitoring_snapshots before "
            "high-confidence product/business rules can fire."
        )
    return f"Loaded {snapshot_count} snapshot row(s); some metrics still missing in payload keys."
