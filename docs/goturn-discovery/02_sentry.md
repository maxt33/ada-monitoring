# GoTurn discovery — Sentry (orgs, projects, environments, issue patterns)

**Status:** template — populate from Sentry UI or API before wiring `SENTRY_*` tokens.

## Organization & projects

| Field | Value |
|-------|--------|
| Sentry org slug | _paste_ |
| Primary project slug (GoTurn client) | _paste_ |
| Project ID (numeric) | _paste_ |
| Other related projects (API, workers) | _paste_ |

## Environments

| Environment | Purpose | Typical release |
|-------------|-----------|-----------------|
| production | | |
| staging | | |

## Issue ownership

- Default assignee / team: _paste_
- Alert routing (email, Slack, PagerDuty): _paste_

## High-volume issue fingerprints (last 30d)

_Paste top 5–10 issues: title, short ID, event count, user count, first/last seen._

| Issue | Events | Users | Notes |
|-------|--------|-------|--------|
| | | | |

## DSN / auth note

Do **not** paste DSN or auth tokens into this file. Document **which** integration uses which project only.

## Ingest contract for Task 8

Which Sentry fields should appear in `monitoring_snapshots.payload` under e.g. `sentry.top_issues[]`?

---

_Reviewer: sign off with name + date when this matches production._
