-- Per-source scheduling. NULL = use the default global cron (every 15 min).
-- Format: standard 5-field cron expression: "minute hour day month weekday".
-- Examples:
--   '*/15 * * * *'  — every 15 minutes (default)
--   '0 9 * * *'     — daily at 09:00
--   '0 9,14 * * *'  — daily at 09:00 and 14:00
--   '*/30 9-21 * * *' — every 30 minutes between 09:00 and 21:00

ALTER TABLE sources
    ADD COLUMN IF NOT EXISTS schedule_cron TEXT;

ALTER TABLE sources
    ADD COLUMN IF NOT EXISTS schedule_enabled BOOLEAN NOT NULL DEFAULT TRUE;

COMMENT ON COLUMN sources.schedule_cron IS
    'Optional 5-field cron expression. When set, scheduler only fetches this source at matching times. NULL = use global default cron.';
COMMENT ON COLUMN sources.schedule_enabled IS
    'Set to FALSE to temporarily pause scheduled fetches without removing schedule_cron.';
