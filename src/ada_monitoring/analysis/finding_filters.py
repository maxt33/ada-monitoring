"""Task 9 global rules: numeric evidence + max findings + deep cost cap."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ada_monitoring.schemas.analysis import Finding

NUMERIC = re.compile(r"\d+(?:\.\d+)?")
MAX_FINDINGS_PER_ANALYSIS = 15
DEEP_COST_CAP_CENTS = 50


def finding_has_numeric_evidence(f: "Finding") -> bool:
    blob = f"{f.evidence}\n{f.recommendation}"
    return bool(NUMERIC.search(blob))


def filter_findings_for_persistence(findings: list["Finding"]) -> list["Finding"]:
    kept = [f for f in findings if finding_has_numeric_evidence(f)]
    return kept[:MAX_FINDINGS_PER_ANALYSIS]


def cap_analysis_cost_cents(*, depth: str, raw_cost: int) -> int:
    if depth == "deep":
        return min(DEEP_COST_CAP_CENTS, raw_cost)
    return raw_cost
