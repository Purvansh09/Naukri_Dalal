-- ============================================================
-- JobAgent — Supabase schema
-- Run this in the Supabase SQL editor (Project > SQL Editor)
-- ============================================================

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- ────────────────────────────────────────────────────────────
-- TABLES
-- ────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS users (
    id                  UUID        PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email               TEXT        NOT NULL UNIQUE,
    full_name           TEXT,
    tier                TEXT        NOT NULL DEFAULT 'starter'
                                    CHECK (tier IN ('starter', 'pro', 'power')),
    razorpay_customer_id TEXT,
    sub_active          BOOLEAN     NOT NULL DEFAULT FALSE,
    sub_start_date      TIMESTAMPTZ,
    followup_delay_days INTEGER     NOT NULL DEFAULT 7,
    relevance_threshold INTEGER     NOT NULL DEFAULT 75,
    gmail_token         JSONB,          -- encrypted OAuth tokens stored as JSON
    sheets_url          TEXT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS base_resumes (
    id          UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id     UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    raw_json    JSONB       NOT NULL,
    pdf_url     TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS applications (
    id                      UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id                 UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id                  TEXT        NOT NULL,
    company                 TEXT        NOT NULL,
    role                    TEXT        NOT NULL,
    jd_summary              TEXT,
    requirements            TEXT[],
    stipend                 TEXT,
    hr_name                 TEXT,
    hr_email                TEXT,
    company_website         TEXT,
    status                  TEXT        NOT NULL DEFAULT 'pending'
                                        CHECK (status IN (
                                            'pending', 'applied', 'borderline',
                                            'skipped', 'manual_required'
                                        )),
    relevance_score         INTEGER     CHECK (relevance_score BETWEEN 0 AND 100),
    resume_version_id       UUID,       -- FK added after resume_versions table
    external_url            TEXT,
    easy_apply              BOOLEAN     NOT NULL DEFAULT FALSE,
    applied_date            TIMESTAMPTZ,
    followup_scheduled_date DATE,
    followup_sent           BOOLEAN     NOT NULL DEFAULT FALSE,
    followup_sent_date      TIMESTAMPTZ,
    sheet_row_index         INTEGER,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS resume_versions (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    application_id  UUID        REFERENCES applications(id) ON DELETE SET NULL,
    tailored_json   JSONB       NOT NULL,
    pdf_url         TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Add FK now that both tables exist (safe to re-run)
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1 FROM pg_constraint WHERE conname = 'fk_resume_version'
  ) THEN
    ALTER TABLE applications
      ADD CONSTRAINT fk_resume_version
      FOREIGN KEY (resume_version_id) REFERENCES resume_versions(id) ON DELETE SET NULL;
  END IF;
END $$;

CREATE TABLE IF NOT EXISTS usage_logs (
    id                  UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id             UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    service             TEXT        NOT NULL,
    prompt_tokens       INTEGER     NOT NULL DEFAULT 0,
    completion_tokens   INTEGER     NOT NULL DEFAULT 0,
    total_tokens        INTEGER     NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS borderline_approvals (
    id              UUID        PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id         UUID        NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    application_id  UUID        NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    score           INTEGER     NOT NULL,
    reasons         TEXT[],
    missing_skills  TEXT[],
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    actioned_at     TIMESTAMPTZ,
    action          TEXT        CHECK (action IN ('approved', 'skipped'))
);

-- ────────────────────────────────────────────────────────────
-- INDEXES
-- ────────────────────────────────────────────────────────────

CREATE INDEX IF NOT EXISTS idx_applications_user_id
    ON applications(user_id);

CREATE INDEX IF NOT EXISTS idx_applications_status
    ON applications(user_id, status);

-- Partial index for the daily follow-up cron query
CREATE INDEX IF NOT EXISTS idx_applications_followup_due
    ON applications(followup_scheduled_date)
    WHERE followup_sent = FALSE AND status = 'applied';

CREATE INDEX IF NOT EXISTS idx_usage_logs_user_period
    ON usage_logs(user_id, created_at DESC);

CREATE INDEX IF NOT EXISTS idx_borderline_approvals_pending
    ON borderline_approvals(user_id)
    WHERE actioned_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_resume_versions_user
    ON resume_versions(user_id, created_at DESC);

-- ────────────────────────────────────────────────────────────
-- ROW LEVEL SECURITY
-- Each user can only see and modify their own rows.
-- The FastAPI backend uses the service role key and bypasses RLS;
-- these policies protect any direct/client access.
-- ────────────────────────────────────────────────────────────

ALTER TABLE users               ENABLE ROW LEVEL SECURITY;
ALTER TABLE base_resumes        ENABLE ROW LEVEL SECURITY;
ALTER TABLE applications        ENABLE ROW LEVEL SECURITY;
ALTER TABLE resume_versions     ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_logs          ENABLE ROW LEVEL SECURITY;
ALTER TABLE borderline_approvals ENABLE ROW LEVEL SECURITY;

-- users
CREATE POLICY "users: own row select"  ON users FOR SELECT  USING (auth.uid() = id);
CREATE POLICY "users: own row insert"  ON users FOR INSERT  WITH CHECK (auth.uid() = id);
CREATE POLICY "users: own row update"  ON users FOR UPDATE  USING (auth.uid() = id);

-- base_resumes
CREATE POLICY "base_resumes: own"       ON base_resumes FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- applications
CREATE POLICY "applications: own select" ON applications FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "applications: own insert" ON applications FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "applications: own update" ON applications FOR UPDATE USING (auth.uid() = user_id);

-- resume_versions
CREATE POLICY "resume_versions: own"    ON resume_versions FOR ALL USING (auth.uid() = user_id) WITH CHECK (auth.uid() = user_id);

-- usage_logs (insert only by service; users can read their own)
CREATE POLICY "usage_logs: own select"  ON usage_logs FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "usage_logs: own insert"  ON usage_logs FOR INSERT WITH CHECK (auth.uid() = user_id);

-- borderline_approvals
CREATE POLICY "approvals: own select"   ON borderline_approvals FOR SELECT USING (auth.uid() = user_id);
CREATE POLICY "approvals: own insert"   ON borderline_approvals FOR INSERT WITH CHECK (auth.uid() = user_id);
CREATE POLICY "approvals: own update"   ON borderline_approvals FOR UPDATE USING (auth.uid() = user_id);
