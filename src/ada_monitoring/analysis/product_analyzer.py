"""Product funnel / UX heuristics for GoTurn (maxt33 scope)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any

from ada_monitoring.analysis.snapshot_reader import SnapshotBundle, data_gap_evidence
from ada_monitoring.schemas.analysis import AnalysisFocus, Finding, TimeRange


def _parse_ts(val: Any) -> datetime | None:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val if val.tzinfo else val.replace(tzinfo=timezone.utc)
    if isinstance(val, str):
        try:
            return datetime.fromisoformat(val.replace("Z", "+00:00"))
        except ValueError:
            return None
    return None


async def analyze_product(
    project_slug: str,
    time_range: TimeRange,
    bundle: SnapshotBundle,
    focus: AnalysisFocus,
) -> list[Finding]:
    if focus != AnalysisFocus.all and focus != AnalysisFocus.product:
        return []

    p = bundle.merged_payload
    n = len(bundle.rows)
    base_evidence = data_gap_evidence(project_slug, time_range, snapshot_count=n)

    if n == 0 or not p:
        return [
            Finding(
                id="F-001",
                category="meta",
                severity="low",
                title="Product signals unavailable (no snapshots)",
                evidence=base_evidence,
                impact="low",
                recommendation="Ship Task 8 snapshot ingest for this project and window, then re-run analysis.",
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

    # Rule: funnel drop-off > 40% between consecutive steps
    funnel = p.get("funnel") or {}
    rates = funnel.get("drop_off_rates") or {}
    if isinstance(rates, dict) and rates:
        for edge, rate in rates.items():
            try:
                r = float(rate)
            except (TypeError, ValueError):
                continue
            if r > 0.40:
                out.append(
                    Finding(
                        id=next_id(),
                        category="product",
                        severity="high" if r > 0.55 else "medium",
                        title=f"Funnel drop-off exceeds 40% on {edge}",
                        evidence=f"Measured drop-off rate={r:.0%} for transition {edge!r} (threshold 40%).",
                        impact="high" if r > 0.55 else "medium",
                        recommendation="Instrument the step with events, review UX friction, and run a focused session replay sample.",
                        effort="M",
                        data_sources=["monitoring_snapshots.funnel"],
                        confidence="medium",
                    )
                )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="product",
                severity="low",
                title="Funnel drop-off not evaluable (missing funnel.drop_off_rates)",
                evidence=base_evidence + " Payload lacks funnel.drop_off_rates.",
                impact="low",
                recommendation="Add funnel step counts and per-edge drop rates to snapshots.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    # Rule: stale features — no use in 14d
    feats = p.get("features") or {}
    last_used = feats.get("last_used_at") or feats.get("last_seen_at")
    if isinstance(last_used, dict) and last_used:
        cutoff = datetime.now(timezone.utc) - timedelta(days=14)
        stale = []
        for name, ts_raw in last_used.items():
            ts = _parse_ts(ts_raw)
            if ts is not None and ts < cutoff:
                stale.append(str(name))
        if stale:
            sample = ", ".join(stale[:8])
            out.append(
                Finding(
                    id=next_id(),
                    category="product",
                    severity="medium",
                    title="Features stale beyond 14 days",
                    evidence=f"Features with last signal before cutoff: {sample}"
                    + (" …" if len(stale) > 8 else ""),
                    impact="medium",
                    recommendation="Confirm telemetry coverage, deprecate dead surfaces, or relaunch with onboarding touchpoints.",
                    effort="M",
                    data_sources=["monitoring_snapshots.features"],
                    confidence="medium",
                )
            )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="product",
                severity="low",
                title="Feature freshness not evaluable",
                evidence="Missing features.last_used_at map in snapshot payload.",
                impact="low",
                recommendation="Emit per-feature last_used_at in Task 8 rollups.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    # Rule: time-to-first-action > 10 minutes (600s)
    sess = p.get("sessions") or {}
    ttfa = sess.get("ttfa_seconds_p50")
    if ttfa is None:
        ttfa = sess.get("median_time_to_first_action_sec")
    try:
        ttfa_f = float(ttfa) if ttfa is not None else None
    except (TypeError, ValueError):
        ttfa_f = None
    if ttfa_f is not None:
        if ttfa_f > 600:
            out.append(
                Finding(
                    id=next_id(),
                    category="product",
                    severity="high",
                    title="Time-to-first-action exceeds 10 minutes (p50)",
                    evidence=f"p50 TTFA={ttfa_f:.0f}s (>600s).",
                    impact="high",
                    recommendation="Shorten first-run path: default action, progressive disclosure, and measure TTFA by platform.",
                    effort="M",
                    data_sources=["monitoring_snapshots.sessions"],
                    confidence="medium",
                )
            )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="product",
                severity="low",
                title="TTFA not evaluable",
                evidence="Missing sessions.ttfa_seconds_p50 / median_time_to_first_action_sec.",
                impact="low",
                recommendation="Add TTFA distribution (at least p50) to snapshots.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    # Power users vs average
    users = p.get("users") or {}
    seg = users.get("segment_counts") or users.get("segments")
    thr = users.get("power_actions_threshold") or users.get("power_user_threshold_actions")
    if isinstance(seg, dict) and seg and thr is not None:
        try:
            thr_i = int(thr)
        except (TypeError, ValueError):
            thr_i = None
        power = float(seg.get("power", seg.get("power_users", 0)) or 0)
        casual = float(seg.get("casual", seg.get("casual_users", 0)) or 0)
        if thr_i and casual > 0 and power / max(casual, 1.0) < 0.05:
            out.append(
                Finding(
                    id=next_id(),
                    category="product",
                    severity="medium",
                    title="Power-user concentration risk",
                    evidence=f"Very few power users vs casual (power={power:g}, casual={casual:g}, threshold={thr_i}).",
                    impact="medium",
                    recommendation="Identify activation behaviors from power cohort and design guided flows for casuals.",
                    effort="L",
                    data_sources=["monitoring_snapshots.users"],
                    confidence="low",
                )
            )
    else:
        out.append(
            Finding(
                id=next_id(),
                category="product",
                severity="low",
                title="Power vs casual mix not evaluable",
                evidence="Need users.segment_counts (or segments) plus power_actions_threshold.",
                impact="low",
                recommendation="Extend snapshot schema with explicit cohort counts.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    # Mobile vs web disparity (completion or TTFA gap > 30% relative)
    plat = sess.get("by_platform") if isinstance(sess, dict) else None
    if isinstance(plat, dict) and "web" in plat and "mobile" in plat:
        web = plat.get("web") or {}
        mob = plat.get("mobile") or {}
        for metric in ("completion_rate", "core_action_rate"):
            try:
                wv = float(web.get(metric)) if web.get(metric) is not None else None
                mv = float(mob.get(metric)) if mob.get(metric) is not None else None
            except (TypeError, ValueError):
                continue
            if wv is None or mv is None or wv == 0:
                continue
            rel_gap = abs(mv - wv) / max(wv, 1e-6)
            if rel_gap > 0.30:
                out.append(
                    Finding(
                        id=next_id(),
                        category="product",
                        severity="high",
                        title=f"Mobile vs web disparity on {metric}",
                        evidence=f"web={wv:.2f}, mobile={mv:.2f} (relative gap {rel_gap:.0%}).",
                        impact="high",
                        recommendation="Prioritize mobile QA on core journey; compare instrumentation parity.",
                        effort="M",
                        data_sources=["monitoring_snapshots.sessions.by_platform"],
                        confidence="medium",
                    )
                )
                break
    else:
        out.append(
            Finding(
                id=next_id(),
                category="product",
                severity="low",
                title="Mobile vs web parity not evaluable",
                evidence="Missing sessions.by_platform.web/mobile comparable metrics.",
                impact="low",
                recommendation="Add aligned KPIs per platform to snapshots.",
                effort="S",
                data_sources=["monitoring_snapshots"],
                confidence="low",
            )
        )

    # Re-number ids F-001.. to keep stable ordering
    for i, f in enumerate(out, start=1):
        f.id = f"F-{i:03d}"
    return out
