CREATE TABLE IF NOT EXISTS jobs (
    job_id BIGSERIAL PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
    status VARCHAR(20) NOT NULL DEFAULT 'scheduled'
        CHECK (status IN ('scheduled', 'queued', 'running', 'completed', 'failed', 'cancelled')),
    scheduled_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    attempts INTEGER NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    max_attempts INTEGER NOT NULL DEFAULT 3 CHECK (max_attempts > 0),
    recurrence_seconds INTEGER CHECK (recurrence_seconds IS NULL OR recurrence_seconds > 0),
    result JSONB,
    last_error TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    started_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_jobs_due
    ON jobs (scheduled_at) WHERE status = 'scheduled';
CREATE INDEX IF NOT EXISTS idx_jobs_status_created
    ON jobs (status, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_jobs_name ON jobs (name);
