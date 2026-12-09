-- 011: live insights, weekly pulse, briefs, site pages, business numbers and integrations.
--
-- Every table here is one workspace's data and follows the 009 pattern: workspace_id defaults
-- to the current workspace, row-level security limits app_tenant to its own rows.
-- tests/test_tenancy.py reads the tenant_tables array below.

-- Insights computed after every round: rule findings, sentiment mix and the live model.
CREATE TABLE IF NOT EXISTS insight_reports (
    report_id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    run_id         uuid NOT NULL REFERENCES bronze_runs (run_id) ON DELETE CASCADE,
    engine_version text NOT NULL,                 -- e.g. insights_v1
    n_answers      int  NOT NULL,                 -- answers in this round
    n_answers_all  int  NOT NULL,                 -- answers the live model learned from
    headline       jsonb NOT NULL DEFAULT '{}',   -- target and leader rates for this round
    insights       jsonb NOT NULL DEFAULT '[]',   -- [{kind, severity, title, detail, evidence}]
    model          jsonb NOT NULL DEFAULT '{}',   -- live model status, scores, drivers
    sentiment      jsonb NOT NULL DEFAULT '[]',   -- per brand label counts
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (run_id, engine_version)
);

-- Source-gap brief per opportunity: what the AI cites instead of you, built from stored data.
CREATE TABLE IF NOT EXISTS content_briefs (
    brief_id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    opportunity_id    uuid NOT NULL REFERENCES opportunities (opportunity_id) ON DELETE CASCADE,
    run_id            uuid NOT NULL REFERENCES bronze_runs (run_id) ON DELETE CASCADE,
    generator_version text NOT NULL,              -- e.g. brief_v1
    brief             jsonb NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (opportunity_id, generator_version)
);

-- Pages read from the brand's own website, waiting for a person to approve them.
CREATE TABLE IF NOT EXISTS site_pages (
    page_id     uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    url         text NOT NULL,
    title       text,
    body_text   text NOT NULL,
    sha256      text NOT NULL,
    http_status int,
    status      text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected')),
    reviewed_by text,
    fetched_at  timestamptz NOT NULL DEFAULT now(),
    reviewed_at timestamptz
);

-- The weekly (or daily) pulse: one schedule per workspace.
CREATE TABLE IF NOT EXISTS schedules (
    schedule_id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    cadence       text NOT NULL DEFAULT 'weekly' CHECK (cadence IN ('daily','weekly')),
    weekday       int  NOT NULL DEFAULT 0 CHECK (weekday BETWEEN 0 AND 6),  -- 0 = Monday
    hour_utc      int  NOT NULL DEFAULT 3 CHECK (hour_utc BETWEEN 0 AND 23),
    panel_version text NOT NULL DEFAULT 'v0',
    providers     text[],                         -- NULL = every engine with a key
    repeats       int  NOT NULL DEFAULT 1 CHECK (repeats BETWEEN 1 AND 5),
    enabled       boolean NOT NULL DEFAULT true,
    next_run_at   timestamptz NOT NULL,
    last_run_at   timestamptz,
    last_status   text,
    last_error    text,
    updated_by    text,
    updated_at    timestamptz NOT NULL DEFAULT now()
);

-- What each pulse found: the rounds it ran and the headline it produced.
CREATE TABLE IF NOT EXISTS pulse_reports (
    pulse_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    schedule_id uuid REFERENCES schedules (schedule_id) ON DELETE SET NULL,
    run_ids     uuid[] NOT NULL DEFAULT '{}',
    report_ids  uuid[] NOT NULL DEFAULT '{}',
    summary     jsonb NOT NULL DEFAULT '{}',
    status      text NOT NULL CHECK (status IN ('completed','failed','partial')),
    error       text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

-- Business numbers imported from the site's analytics (e.g. a GA4 CSV export).
CREATE TABLE IF NOT EXISTS traffic_imports (
    import_id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    filename    text,
    sha256      text NOT NULL,
    n_rows      int  NOT NULL,
    imported_by text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS traffic_daily (
    day            date NOT NULL,
    source         text NOT NULL,                 -- referrer / session source as exported
    landing_page   text NOT NULL DEFAULT '',
    sessions       int  NOT NULL DEFAULT 0,
    conversions    numeric(14,2),
    revenue        numeric(14,2),
    ai_engine      text,                          -- chatgpt | perplexity | gemini | ... ; NULL = not AI
    import_id      uuid NOT NULL REFERENCES traffic_imports (import_id) ON DELETE CASCADE
);

-- When a fix went live: the anchor for before / after comparisons.
CREATE TABLE IF NOT EXISTS change_log (
    change_id      uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    title          text NOT NULL,
    url            text,
    category       text,                          -- prompt category the change targets
    opportunity_id uuid REFERENCES opportunities (opportunity_id) ON DELETE SET NULL,
    live_on        date NOT NULL,
    created_by     text,
    created_at     timestamptz NOT NULL DEFAULT now()
);

-- Outbound webhooks: push events to a CRM, Slack, Zapier or any HTTPS endpoint.
CREATE TABLE IF NOT EXISTS webhooks (
    webhook_id   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name         text NOT NULL,
    url          text NOT NULL,
    secret       text NOT NULL,                   -- HMAC-SHA256 signing secret
    events       text[] NOT NULL,
    enabled      boolean NOT NULL DEFAULT true,
    created_by   text,
    created_at   timestamptz NOT NULL DEFAULT now(),
    last_status  int,
    last_error   text,
    last_sent_at timestamptz
);

CREATE TABLE IF NOT EXISTS webhook_deliveries (
    delivery_id bigserial PRIMARY KEY,
    webhook_id  uuid NOT NULL REFERENCES webhooks (webhook_id) ON DELETE CASCADE,
    event       text NOT NULL,
    payload     jsonb NOT NULL,
    status_code int,
    error       text,
    created_at  timestamptz NOT NULL DEFAULT now()
);

DO $$
DECLARE
    t text;
    tenant_tables text[] := ARRAY[
        'insight_reports', 'content_briefs', 'site_pages', 'schedules', 'pulse_reports',
        'traffic_imports', 'traffic_daily', 'change_log', 'webhooks', 'webhook_deliveries'];
BEGIN
    FOREACH t IN ARRAY tenant_tables LOOP
        EXECUTE format('ALTER TABLE %I ADD COLUMN IF NOT EXISTS workspace_id uuid
                        REFERENCES workspaces (workspace_id) ON DELETE CASCADE', t);
        EXECUTE format('ALTER TABLE %I ALTER COLUMN workspace_id SET DEFAULT current_workspace_id()', t);
        EXECUTE format('ALTER TABLE %I ALTER COLUMN workspace_id SET NOT NULL', t);
        EXECUTE format('CREATE INDEX IF NOT EXISTS %I ON %I (workspace_id)', t || '_ws_idx', t);
        EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY', t);
        EXECUTE format('DROP POLICY IF EXISTS tenant_isolation ON %I', t);
        EXECUTE format('CREATE POLICY tenant_isolation ON %I TO app_tenant
                        USING (workspace_id = current_workspace_id())
                        WITH CHECK (workspace_id = current_workspace_id())', t);
        EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON %I TO app_tenant', t);
    END LOOP;
END $$;
GRANT USAGE, SELECT ON SEQUENCE webhook_deliveries_delivery_id_seq TO app_tenant;

-- Keys that are unique within a workspace.
CREATE UNIQUE INDEX IF NOT EXISTS site_pages_ws_url_key ON site_pages (workspace_id, url);
CREATE UNIQUE INDEX IF NOT EXISTS schedules_ws_key ON schedules (workspace_id);
CREATE UNIQUE INDEX IF NOT EXISTS traffic_daily_key
    ON traffic_daily (workspace_id, day, source, landing_page);
CREATE INDEX IF NOT EXISTS schedules_due_idx ON schedules (next_run_at) WHERE enabled;
CREATE INDEX IF NOT EXISTS insight_reports_created_idx ON insight_reports (workspace_id, created_at DESC);

INSERT INTO schema_migrations (filename) VALUES ('011_insights_automation.sql') ON CONFLICT DO NOTHING;
