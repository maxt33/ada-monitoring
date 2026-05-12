# GoTurn discovery — Amplitude (projects, apps, key events, funnels)

**Status:** template — populate from Amplitude UI or export.

## Workspace

| Field | Value |
|-------|--------|
| Amplitude org / workspace | _paste_ |
| Primary app / project name | _paste_ |
| App ID / API key name (not the key) | _paste_ |

## Platforms

| Platform | % traffic (approx) | Notes |
|----------|--------------------|--------|
| Web | | |
| iOS | | |
| Android | | |

## Core events (exact string names)

_Paste event names as instrumented in code — spelling must match._

| Event | Description | Critical? |
|-------|-------------|-----------|
| | | |

## Key funnels (if defined)

| Funnel name | Steps (ordered) | Primary drop-off step |
|-------------|-----------------|------------------------|
| | | |

## Retention / engagement definitions

- DAU/MAU definition in product: _paste_
- Core action used for growth: _paste_

## Ingest contract for Task 8

Map to `monitoring_snapshots.payload` keys expected by `snapshot_reader.py` (e.g. `funnel`, `engagement`, `retention`, `hourly_activity`).

---

_Reviewer: sign off with name + date when this matches production._
