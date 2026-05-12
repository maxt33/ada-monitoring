"""Business / growth metrics from snapshots (DAU, retention, cohorts)."""

from __future__ import annotations

from typing import Any

from ada_monitoring.analysis.snapshot_reader import SnapshotBundle, data_gap_evidence
from ada_monitoring.schemas.analysis import AnalysisFocus, Finding, TimeRange


async def analyze_business(
    project_slug: str,
    time_range: TimeRange,
    bundle: SnapshotBundle,
    focus: AnalysisFocus,
) -> list[Finding]:
    if focus != AnalysisFocus.all and focus != AnalysisFocus.business:
        return []

    p = bundle.merged_payload
    n = len(bundle.rows)
    gap = data_gap_evidence(project_slug, time_range, snapshot_count=n)

    if n == 0 or not p:
        return [
            Finding(
                id="F-001",
                category="meta",
                severity="low",
                title="Business metrics unavailable (no snapshots)",
                evidence=gap,
                impact="low",
                recommendation="Enable Task 8 business rollup into monitoring_snapshots.payload.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        ]

    out: list[Finding] = []
    seq = 0

    def next_id() -> str:
        nonlocal seq
        seq += 1
        return f"F-{seq:03d}"

    eng = p.get("engagement") or {}
    dau = eng.get("dau")
    mau = eng.get("mau")
    if dau is not None and mau not in (None, 0):
        try:
            ratio = float(dau) / float(mau)
        except (TypeError, ValueError):
            ratio = None
        if ratio is not None and ratio < 0.10:
            out.append(
                Finding(
                    id=next_id(),
                    category="business",
                    severity="medium",
                    title="DAU/MAU stickiness below 10%",
                    evidence=f"dau={dau}, mau={mau}, ratio={ratio:.1%}.",
                    impact="medium",
                    recommendation="Focus on weekly habit loop: notifications, saved progress, lightweight return reason.",
                    effort="L",
                    data_sources=["monitoring_snapshots.engagement"],
                    confidence="medium",
                )
            )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="business",
                severity="low",
                title="DAU/MAU not evaluable",
                evidence=gap + " Need engagement.dau and engagement.mau.",
                impact="low",
                recommendation="Add DAU/MAU to weekly snapshot payload.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    wow = p.get("core_action_wow_change")
    if wow is not None:
        try:
            w = float(wow)
        except (TypeError, ValueError):
            w = None
        if w is not None and w < -0.15:
            out.append(
                Finding(
                    id=next_id(),
                    category="business",
                    severity="high",
                    title="Core action down materially week-over-week",
                    evidence=f"core_action_wow_change={w:.1%}.",
                    impact="high",
                    recommendation="Segment drop by channel/cohort; verify tracking first, then product regression triage.",
                    effort="M",
                    data_sources=["monitoring_snapshots"],
                    confidence="medium",
                )
            )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="business",
                severity="low",
                title="WoW core action trend not evaluable",
                evidence="Missing core_action_wow_change in payload.",
                impact="low",
                recommendation="Emit WoW normalized core action metric in Task 8 rollup.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    ret = p.get("retention") or {}
    for label, thresh in (("d1", 0.25), ("d7", 0.12), ("d30", 0.05)):
        key = label
        val = ret.get(key)
        if val is None:
            continue
        try:
            v = float(val)
        except (TypeError, ValueError):
            continue
        if v < thresh:
            out.append(
                Finding(
                    id=next_id(),
                    category="business",
                    severity="medium",
                    title=f"Retention {label.upper()} below heuristic floor",
                    evidence=f"{label}={v:.1%} (<{thresh:.0%}).",
                    impact="medium",
                    recommendation="Audit onboarding completion + first success moment; compare cohorts.",
                    effort="L",
                    data_sources=["monitoring_snapshots.retention"],
                    confidence="medium",
                )
            )

    if not any(f.title.startswith("Retention") for f in out) and not ret:
        out.append(
            Finding(
                id=next_id(),
                category="business",
                severity="low",
                title="Retention D1/D7/D30 not evaluable",
                evidence="Missing retention map with d1,d7,d30 ratios.",
                impact="low",
                recommendation="Add cohort retention snapshot keys.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    tod = p.get("hourly_activity") or p.get("time_of_day_buckets")
    if isinstance(tod, dict) and tod:
        # simple spread: if one hour > 50% of events, flag concentration risk
        try:
            vals = [float(x) for x in tod.values()]
            s = sum(vals) or 1.0
            peak = max(v / s for v in vals)
        except (TypeError, ValueError):
            peak = 0.0
        if peak > 0.50:
            out.append(
                Finding(
                    id=next_id(),
                    category="business",
                    severity="low",
                    title="Activity concentrated in a narrow time-of-day band",
                    evidence=f"Largest bucket share ~{peak:.0%} of events.",
                    impact="medium",
                    recommendation="Check timezone alignment for global users; consider async UX.",
                    effort="M",
                    data_sources=["monitoring_snapshots.hourly_activity"],
                    confidence="low",
                )
            )

    cohorts = p.get("cohorts")
    if cohorts is None:
        out.append(
            Finding(
                id=next_id(),
                category="business",
                severity="low",
                title="Cohort tables not present",
                evidence="Optional cohorts[] not in payload.",
                impact="low",
                recommendation="Add compact cohort summaries (size + retention) when ready.",
                effort="M",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    for i, f in enumerate(out, start=1):
        f.id = f"F-{i:03d}"
    return out
