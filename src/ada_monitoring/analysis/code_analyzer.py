"""Code health signals: Sentry / Vercel / GitHub — API-first, no tokens in repo."""

from __future__ import annotations

import os
from typing import Any

import httpx

from ada_monitoring.config import Settings
from ada_monitoring.schemas.analysis import AnalysisFocus, Finding


async def analyze_code(
    project_slug: str,
    focus: AnalysisFocus,
    settings: Settings,
) -> list[Finding]:
    if focus != AnalysisFocus.all and focus != AnalysisFocus.code:
        return []

    findings: list[Finding] = []
    seq = 0

    def next_id() -> str:
        nonlocal seq
        seq += 1
        return f"F-{seq:03d}"

    # --- GitHub: prefer HTTP API when GITHUB_TOKEN present ---
    # TODO: add explicit repo mapping per project_slug in ada_state or monitoring config.
    token = (settings.github_token or os.getenv("GITHUB_TOKEN", "")).strip()
    default_repo = os.getenv("GITHUB_DEFAULT_REPO", "").strip()  # e.g. maxt33/goturn
    if token and default_repo:
        headers = {
            "Authorization": f"Bearer {token}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        }
        url = f"https://api.github.com/repos/{default_repo}/commits?per_page=5"
        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                r = await client.get(url, headers=headers)
            if r.status_code == 200:
                commits = r.json()
                if not isinstance(commits, list):
                    commits = []
                if len(commits) >= 4:
                    findings.append(
                        Finding(
                            id=next_id(),
                            category="code",
                            severity="low",
                            title="Recent commit cadence detected via GitHub API",
                            evidence=f"Fetched {len(commits)} recent commits from {default_repo!r}.",
                            impact="low",
                            recommendation="Keep shipping small diffs; ensure CI green before merge.",
                            effort="S",
                            data_sources=["github.api"],
                            confidence="medium",
                        )
                    )
            else:
                findings.append(
                    Finding(
                        id=next_id(),
                        category="code",
                        severity="low",
                        title="GitHub API returned non-success",
                        evidence=f"status={r.status_code} for {url} (body truncated in logs only).",
                        impact="low",
                        recommendation="Verify token scopes (repo read) and repository visibility.",
                        effort="S",
                        data_sources=["github.api"],
                        confidence="low",
                    )
                )
        except Exception as exc:  # noqa: BLE001
            findings.append(
                Finding(
                    id=next_id(),
                    category="code",
                    severity="low",
                    title="GitHub API call failed",
                    evidence=f"HTTP error: {exc!s}",
                    impact="low",
                    recommendation="Check outbound HTTPS and token validity (env GITHUB_TOKEN).",
                    effort="S",
                    data_sources=["github.api"],
                    confidence="low",
                )
            )
    else:
        findings.append(
            Finding(
                id=next_id(),
                category="code",
                severity="low",
                title="GitHub patterns skipped (no token or GITHUB_DEFAULT_REPO)",
                evidence=(
                    "Set env GITHUB_TOKEN and GITHUB_DEFAULT_REPO (e.g. owner/repo) to enable "
                    "commit/PR heuristics via HTTP API. gh CLI is intentionally not required."
                ),
                impact="low",
                recommendation="Configure read-only token in deployment env (never commit it).",
                effort="S",
                data_sources=["github.api"],
                confidence="low",
            )
        )

    # --- Sentry stub ---
    sentry_tok = (settings.sentry_api_token or os.getenv("SENTRY_API_TOKEN", "")).strip()
    if not sentry_tok:
        findings.append(
            Finding(
                id=next_id(),
                category="code",
                severity="low",
                title="Sentry error budget not evaluated (SENTRY_API_TOKEN unset)",
                evidence="TODO: wire Sentry org/project issues trend API when token available.",
                impact="low",
                recommendation="Add token and map project_slug → Sentry project slug.",
                effort="M",
                data_sources=["sentry.api"],
                confidence="low",
            )
        )

    # --- Vercel stub ---
    vercel_tok = (settings.vercel_api_token or os.getenv("VERCEL_API_TOKEN", "")).strip()
    if not vercel_tok:
        findings.append(
            Finding(
                id=next_id(),
                category="code",
                severity="low",
                title="Vercel deploy health not evaluated (VERCEL_API_TOKEN unset)",
                evidence="TODO: call Vercel deployments API for error rate / rollbacks.",
                impact="low",
                recommendation="Provision read token; correlate deploys with snapshot windows.",
                effort="M",
                data_sources=["vercel.api"],
                confidence="low",
            )
        )

    for i, f in enumerate(findings, start=1):
        f.id = f"F-{i:03d}"
    return findings
