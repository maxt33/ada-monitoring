-- Task 9 Step 7: resolution timestamps + validated_fixes for 14-day validation loop.
BEGIN;

ALTER TABLE ada_monitoring.findings
    ADD COLUMN IF NOT EXISTS resolved_at TIMESTAMPTZ;

CREATE TABLE IF NOT EXISTS ada_monitoring.validated_fixes (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    finding_id          UUID NOT NULL REFERENCES ada_monitoring.findings(id) ON DELETE CASCADE,
    analysis_id         UUID REFERENCES ada_monitoring.analyses(id) ON DELETE SET NULL,
    resolved_at         TIMESTAMPTZ NOT NULL,
    validated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    metric_before         NUMERIC(20, 6),
    metric_after          NUMERIC(20, 6),
    improvement_pct       NUMERIC(20, 4),
    status                  TEXT NOT NULL
        CHECK (status IN ('validated', 'no_change', 'regressed'))
);

CREATE UNIQUE INDEX IF NOT EXISTS ux_validated_fixes_finding
    ON ada_monitoring.validated_fixes (finding_id);

COMMIT;
