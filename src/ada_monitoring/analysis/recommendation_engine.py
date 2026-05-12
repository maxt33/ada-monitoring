"""Merge analyzer outputs, rank actions, derive anti-recommendations."""

from __future__ import annotations

from ada_monitoring.schemas.analysis import (
    AntiRecommendation,
    Finding,
    RankedAction,
    effort_to_numeric,
    impact_to_numeric,
)
from ada_monitoring.analysis.discord_summary import build_discord_summary_text


def merge_and_rank(
    findings: list[Finding],
    *,
    project_slug: str,
) -> tuple[list[Finding], list[RankedAction], list[AntiRecommendation], str]:
    """Returns renumbered findings, top_3_actions, anti_recommendations, summary text."""

    severity_rank = {"critical": 5, "high": 4, "medium": 3, "low": 2, "info": 1}
    sorted_f = sorted(
        findings,
        key=lambda f: (severity_rank.get(f.severity, 0), impact_to_numeric(f.impact)),
        reverse=True,
    )
    for i, f in enumerate(sorted_f, start=1):
        f.id = f"F-{i:03d}"

    actions: list[RankedAction] = []
    for f in sorted_f:
        if f.category == "meta" and "unavailable" in f.title.lower():
            continue
        is_ = impact_to_numeric(f.impact)
        es = effort_to_numeric(f.effort)
        score = is_ * (1.0 / es)
        actions.append(
            RankedAction(
                rank=0,
                title=f.title,
                rationale=f.recommendation,
                finding_ids=[f.id],
                impact_score=is_,
                effort_score=es,
                score=round(score, 4),
            )
        )
    actions.sort(key=lambda a: a.score, reverse=True)
    for i, a in enumerate(actions[:10], start=1):
        a.rank = i
    top3 = actions[:3]

    anti_list: list[AntiRecommendation] = _derive_anti_recommendations(sorted_f, project_slug)

    summary = build_discord_summary_text(
        project_slug=project_slug,
        top_findings=sorted_f[:3],
        anti=anti_list[0] if anti_list else None,
    )
    return sorted_f, top3, anti_list, summary


def _derive_anti_recommendations(findings: list[Finding], project_slug: str) -> list[AntiRecommendation]:
    anti: list[AntiRecommendation] = []
    low_conf_meta = sum(
        1
        for f in findings
        if f.category == "meta" or f.confidence == "low" or "not evaluable" in f.title.lower()
    )
    if low_conf_meta >= 3:
        anti.append(
            AntiRecommendation(
                title="Do not fund a large redesign while telemetry is gapped",
                rationale=f"{low_conf_meta} signals are low-confidence or missing ingest for {project_slug!r}.",
                risk="Expensive UI churn without measurement will not prove ROI.",
            )
        )

    funnel_hot = any("Funnel drop-off" in f.title for f in findings if f.severity in ("high", "critical"))
    if funnel_hot:
        anti.append(
            AntiRecommendation(
                title="Do not add new top-of-funnel features before fixing the broken step",
                rationale="Funnel drop-off already exceeds the 40% guardrail.",
                risk="More traffic amplifies drop-off cost and confounds attribution.",
            )
        )

    if not anti:
        anti.append(
            AntiRecommendation(
                title="Do not expand paid acquisition until weekly review confirms retention",
                rationale="Default conservative stance when anti-recommendations are otherwise empty.",
                risk="Spend scales problems in onboarding faster than product iteration.",
            )
        )
    return anti
