-- Task 9: ada-monitoring schema, analyses, denormalized findings, Task 8 snapshot hook.
BEGIN;

CREATE SCHEMA IF NOT EXISTS ada_monitoring;

-- Raw rollup payloads from Task 8 collectors (empty until ingestion runs).
CREATE TABLE IF NOT EXISTS ada_monitoring.monitoring_snapshots (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_slug    TEXT NOT NULL,
    period_start    TIMESTAMPTZ NOT NULL,
    period_end      TIMESTAMPTZ NOT NULL,
    source          TEXT NOT NULL DEFAULT 'task8_rollup',
    payload         JSONB NOT NULL DEFAULT '{}',
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_monitoring_snapshots_project_time
    ON ada_monitoring.monitoring_snapshots (project_slug, period_end DESC);

COMMENT ON TABLE ada_monitoring.monitoring_snapshots IS
    'Time-bounded JSON payloads produced by Task 8 monitoring ingest; analyzers read these and never invent metrics when absent.';

CREATE TABLE IF NOT EXISTS ada_monitoring.analyses (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_slug            TEXT NOT NULL,
    time_range              JSONB NOT NULL,
    focus                   TEXT NOT NULL DEFAULT 'all',
    depth                   TEXT NOT NULL DEFAULT 'standard',
    findings                JSONB NOT NULL DEFAULT '[]',
    summary                 TEXT NOT NULL DEFAULT '',
    top_3_actions           JSONB NOT NULL DEFAULT '[]',
    anti_recommendations    JSONB NOT NULL DEFAULT '[]',
    recommendation_scores   JSONB NOT NULL DEFAULT '{}',
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    cost_cents              INT NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_analyses_project_created
    ON ada_monitoring.analyses (project_slug, created_at DESC);

CREATE TABLE IF NOT EXISTS ada_monitoring.findings (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    analysis_id       UUID NOT NULL REFERENCES ada_monitoring.analyses(id) ON DELETE CASCADE,
    project_slug        TEXT NOT NULL,
    finding_ref         TEXT NOT NULL,
    category            TEXT NOT NULL,
    severity            TEXT NOT NULL,
    title               TEXT NOT NULL,
    evidence            TEXT NOT NULL,
    impact              TEXT NOT NULL,
    recommendation      TEXT NOT NULL,
    effort              TEXT NOT NULL,
    data_sources        JSONB NOT NULL DEFAULT '[]',
    confidence          TEXT NOT NULL DEFAULT 'low',
    status              TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open', 'resolved', 'dismissed')),
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_findings_analysis_ref
    ON ada_monitoring.findings (analysis_id, finding_ref);

CREATE INDEX IF NOT EXISTS idx_findings_project_status
    ON ada_monitoring.findings (project_slug, status, severity);

COMMIT;
