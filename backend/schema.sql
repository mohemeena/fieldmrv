-- FieldMRV initial schema (PostgreSQL)
-- Design notes:
--  * Client-generated UUID primary keys on activities/photos so offline submissions
--    can be retried safely (upsert = idempotent sync).
--  * Evidence requirements live in JSONB per project, so the same system can later
--    support non-biochar projects without schema changes.
--  * Flags are "needs review", never "fraud" -- matches the proposal.

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

CREATE TYPE user_role       AS ENUM ('manager', 'field_worker');
CREATE TYPE activity_status AS ENUM ('draft', 'submitted', 'flagged', 'approved', 'rejected');
CREATE TYPE flag_status     AS ENUM ('open', 'resolved', 'dismissed');
CREATE TYPE flag_severity   AS ENUM ('info', 'warning', 'error');

CREATE TABLE users (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    full_name     TEXT NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE projects (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name          TEXT NOT NULL,
    project_type  TEXT NOT NULL DEFAULT 'biochar',
    description   TEXT,
    -- e.g. {"required_fields":["production_date","feedstock","method","quantity_kg"],
    --       "min_photos":2, "max_site_distance_m":500}
    evidence_config JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by    UUID NOT NULL REFERENCES users(id),
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Role is per project, so one person can manage one project and work in another.
CREATE TABLE project_members (
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id    UUID NOT NULL REFERENCES users(id)    ON DELETE CASCADE,
    role       user_role NOT NULL,
    PRIMARY KEY (project_id, user_id)
);

CREATE TABLE sites (
    id         UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name       TEXT NOT NULL,
    latitude   DOUBLE PRECISION,
    longitude  DOUBLE PRECISION,
    notes      TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE activities (
    id               UUID PRIMARY KEY,               -- generated on the device
    project_id       UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    site_id          UUID NOT NULL REFERENCES sites(id),
    submitted_by     UUID NOT NULL REFERENCES users(id),
    activity_type    TEXT NOT NULL DEFAULT 'biochar_production',
    status           activity_status NOT NULL DEFAULT 'submitted',
    -- Activity-specific fields: production_date, feedstock, method, quantity_kg...
    data             JSONB NOT NULL DEFAULT '{}'::jsonb,
    -- Device-captured metadata, kept separate so rules can compare it to `data`
    captured_at      TIMESTAMPTZ,                    -- device time at capture
    captured_lat     DOUBLE PRECISION,
    captured_lng     DOUBLE PRECISION,
    received_at      TIMESTAMPTZ NOT NULL DEFAULT now(),  -- server time at sync
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_activities_project ON activities(project_id, status);
CREATE INDEX idx_activities_site    ON activities(site_id);

CREATE TABLE photos (
    id          UUID PRIMARY KEY,                    -- generated on the device
    activity_id UUID NOT NULL REFERENCES activities(id) ON DELETE CASCADE,
    storage_key TEXT NOT NULL,                       -- object-storage key, NOT the image
    content_type TEXT NOT NULL,
    taken_at    TIMESTAMPTZ,
    latitude    DOUBLE PRECISION,
    longitude   DOUBLE PRECISION,
    sha256      TEXT,                                -- helps detect duplicate photos
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_photos_activity ON photos(activity_id);
CREATE INDEX idx_photos_sha256   ON photos(sha256);

CREATE TABLE review_flags (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    activity_id UUID NOT NULL REFERENCES activities(id) ON DELETE CASCADE,
    rule_code   TEXT NOT NULL,        -- 'MISSING_FIELD','TIMESTAMP_CONFLICT','LOCATION_MISMATCH','POSSIBLE_DUPLICATE'
    severity    flag_severity NOT NULL DEFAULT 'warning',
    message     TEXT NOT NULL,
    status      flag_status NOT NULL DEFAULT 'open',
    resolved_by UUID REFERENCES users(id),
    resolved_at TIMESTAMPTZ,
    resolution_note TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_flags_activity ON review_flags(activity_id, status);

-- Subsequent schema changes are applied by Alembic migrations.
