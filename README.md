# ada-monitoring

HTTP service for **Task 9 / GoTurn project analyst**: findings, deep/shallow analysis, weekly digest (includes ≥1 anti-recommendation), and **validated_fixes** after resolution.

## Preconditions

- **PostgreSQL**: set `DATABASE_URL` to apply schema `ada_monitoring.*` (see `src/monitoring/schema.sql`). Without it, the service starts with an **in-memory** store and **low-confidence** placeholder findings — fine for cockpit wiring and local demos.
- **High-confidence telemetry** (Sentry / Amplitude / Supabase-backed evidence trails) **requires Task 8 discovery snapshots** and `MONITORING_TASK8_SNAPSHOTS=1` when using Postgres.

## Run

```bash
cd ada-monitoring
pip install -e ".[dev]"
# optional: export DATABASE_URL=postgresql://...
export JWT_SECRET=dev-secret   # required for POST /internal/validation/tick
python -m uvicorn monitoring.main:app --host 0.0.0.0 --port 8098
```

## Watcher (`analysis_validation_check`)

Mirrors **ada-proactive → orchestrator** style: mint internal JWT, `POST /internal/validation/tick`.

```bash
export JWT_SECRET=dev-secret
export MONITORING_URL=http://127.0.0.1:8098
# optional: dev interval (seconds) instead of daily
export VALIDATION_TICK_SECONDS=300
ada-monitoring-watcher
```

## Global rules (enforced)

- **Anti-generic**: findings without numeric evidence in evidence/recommendation are dropped (`recommendation_engine`).
- **Max 15** findings per analysis.
- **Deep cost cap**: `cost_cents` ≤ **50** (`analyses.cost_cents` in Postgres).
- **Anti-recommendation**: weekly digest always includes ≥1 anti-rec item.

## API (excerpt)

| Method | Path |
|--------|------|
| GET | `/health` |
| GET | `/projects/{slug}/findings/summary` |
| GET | `/projects/{slug}/findings` |
| POST | `/projects/{slug}/analyze?depth=deep` |
| POST | `/findings/{id}/resolve` |
| POST | `/internal/validation/tick` (Bearer internal JWT) |

## Cockpit

Cockpit proxies via `MONITORING_API_URL` (default `http://127.0.0.1:8098`) through `GET|POST /api/monitoring/*` (see `code/cockpit`).

## Prod rsync (no secrets)

1. Rsync `ada-monitoring/` to the app host (same layout as dev).
2. On host: create venv, `pip install -e .`, set `DATABASE_URL`, `JWT_SECRET`, `MONITORING_PORT=8098`.
3. Run **systemd** (or **supervisord**) unit for `uvicorn monitoring.main:app` and a second unit for `ada-monitoring-watcher` with the same env.
4. Point cockpit `MONITORING_API_URL` at the tunneled or internal URL (`http://127.0.0.1:8098` or service DNS).
