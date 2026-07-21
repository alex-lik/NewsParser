-- Migration v2: Breaking news, locale gate, engagement feedback loop
-- Run after init_db.sql

-- ═══════════════════════════════════════════════════════════════
-- Feature 1: One-post-per-event — cluster digest support
-- ═══════════════════════════════════════════════════════════════
ALTER TABLE event_clusters ADD COLUMN IF NOT EXISTS digest_post_text TEXT;
ALTER TABLE event_clusters ADD COLUMN IF NOT EXISTS digest_generated BOOLEAN DEFAULT FALSE;
ALTER TABLE event_clusters ADD COLUMN IF NOT EXISTS digest_article_id INTEGER REFERENCES articles(id) ON DELETE SET NULL;

-- ═══════════════════════════════════════════════════════════════
-- Feature 2: Breaking news detection
-- ═══════════════════════════════════════════════════════════════
ALTER TABLE articles ADD COLUMN IF NOT EXISTS is_breaking BOOLEAN DEFAULT FALSE;
ALTER TABLE event_clusters ADD COLUMN IF NOT EXISTS is_breaking BOOLEAN DEFAULT FALSE;
ALTER TABLE event_clusters ADD COLUMN IF NOT EXISTS source_count INTEGER DEFAULT 1;

CREATE INDEX IF NOT EXISTS idx_articles_breaking ON articles(is_breaking) WHERE is_breaking = TRUE;
CREATE INDEX IF NOT EXISTS idx_clusters_breaking ON event_clusters(is_breaking) WHERE is_breaking = TRUE;

-- ═══════════════════════════════════════════════════════════════
-- Feature 3: Locale-purity gate — per-channel locale enforcement
-- ═══════════════════════════════════════════════════════════════
ALTER TABLE topics ADD COLUMN IF NOT EXISTS locale TEXT; -- 'uk', 'ru', 'en', or NULL (any)

-- ═══════════════════════════════════════════════════════════════
-- Feature 5: Engagement feedback loop — post metrics
-- ═══════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS post_metrics (
    id              SERIAL PRIMARY KEY,
    article_id      INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    cluster_id      INTEGER REFERENCES event_clusters(id) ON DELETE SET NULL,
    tg_message_id   BIGINT,
    tg_chat_id      TEXT,
    channel_name    TEXT,
    views           INTEGER DEFAULT 0,
    reactions       INTEGER DEFAULT 0,
    forwards        INTEGER DEFAULT 0,
    replies         INTEGER DEFAULT 0,
    collected_at    TIMESTAMP DEFAULT NOW(),
    UNIQUE(tg_message_id, tg_chat_id)
);

CREATE INDEX IF NOT EXISTS idx_post_metrics_article ON post_metrics(article_id);
CREATE INDEX IF NOT EXISTS idx_post_metrics_collected ON post_metrics(collected_at);

-- Store TG message_id on article for metrics lookup
ALTER TABLE articles ADD COLUMN IF NOT EXISTS tg_message_id BIGINT;
ALTER TABLE articles ADD COLUMN IF NOT EXISTS tg_chat_id TEXT;
