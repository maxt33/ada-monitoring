"""
Discord weekly digest layout (GoTurn / maxt33 scope).

We intentionally keep this as plain-text friendly Markdown for webhooks.

Format (Sunday digest or any analyze_project push):
  Title line: **Goturn — monitoring digest**
  Section **Top findings (max 3)** — numbered list, each item:
    `1)` **Severity** — Title — one-line evidence
  Section **Anti-recommendation** — exactly one bullet highlighting what *not* to do
    (pulled from `anti_recommendations[0]` when present) to prevent thrash.

Rationale: Discord readers skim; three items is the cognitive sweet spot before noise.
The anti-recommendation pairs with the top findings so the team avoids optimistic work
that conflicts with current data quality or funnel reality.
"""

from __future__ import annotations

from ada_monitoring.schemas.analysis import AntiRecommendation, Finding


def build_discord_summary_text(
    *,
    project_slug: str,
    top_findings: list[Finding],
    anti: AntiRecommendation | None,
) -> str:
    lines: list[str] = [
        f"**{project_slug} — monitoring digest**",
        "",
        "**Top findings (max 3)**",
    ]
    for i, f in enumerate(top_findings[:3], start=1):
        ev = (f.evidence or "").replace("\n", " ")
        if len(ev) > 220:
            ev = ev[:217] + "…"
        lines.append(f"{i}) **{f.severity.upper()}** — {f.title} — {ev}")

    lines.append("")
    lines.append("**Anti-recommendation**")
    if anti:
        lines.append(f"- {anti.title}: {anti.rationale}")
    else:
        lines.append("- Hold major scope expansion until the next snapshot-backed review.")

    return "\n".join(lines)
