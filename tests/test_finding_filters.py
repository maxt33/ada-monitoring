from ada_monitoring.analysis.finding_filters import (
    DEEP_COST_CAP_CENTS,
    MAX_FINDINGS_PER_ANALYSIS,
    cap_analysis_cost_cents,
    filter_findings_for_persistence,
    finding_has_numeric_evidence,
)
from ada_monitoring.schemas.analysis import Finding


def test_numeric_gate() -> None:
    f_ok = Finding(
        id="F-001",
        category="product",
        severity="high",
        title="t",
        evidence="Latency **420ms**",
        impact="high",
        recommendation="Target **280ms**",
        effort="M",
    )
    f_bad = Finding(
        id="F-002",
        category="product",
        severity="low",
        title="t",
        evidence="slow",
        impact="low",
        recommendation="speed up",
        effort="S",
    )
    assert finding_has_numeric_evidence(f_ok)
    assert not finding_has_numeric_evidence(f_bad)


def test_cap_and_max() -> None:
    many = [
        Finding(
            id=f"F-{i:03d}",
            category="product",
            severity="medium",
            title="x",
            evidence=f"**{i}**",
            impact="medium",
            recommendation=f"**{i+1}**",
            effort="M",
        )
        for i in range(40)
    ]
    out = filter_findings_for_persistence(many)
    assert len(out) == MAX_FINDINGS_PER_ANALYSIS
    assert cap_analysis_cost_cents(depth="deep", raw_cost=999) <= DEEP_COST_CAP_CENTS
