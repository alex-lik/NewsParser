-- Migration v3: Features 6-12 schema

-- ═══════════════════════════════════════════════════════════════
-- Feature 9: Telegram sources — add source_type column
-- ═══════════════════════════════════════════════════════════════
ALTER TABLE sources ADD COLUMN IF NOT EXISTS source_type VARCHAR(10) DEFAULT 'rss';

-- ═══════════════════════════════════════════════════════════════
-- Feature 10: A/B headlines
-- ═══════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS ab_headlines (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    variant_text TEXT NOT NULL,
    variant_index SMALLINT DEFAULT 0,
    is_selected BOOLEAN DEFAULT FALSE,
    judge_reason TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_ab_headlines_article ON ab_headlines(article_id);
CREATE INDEX IF NOT EXISTS idx_ab_headlines_selected ON ab_headlines(article_id, is_selected);

-- Add selected_headline column to articles for quick access
ALTER TABLE articles ADD COLUMN IF NOT EXISTS selected_headline TEXT;

-- ═══════════════════════════════════════════════════════════════
-- Feature 11: Claim verification
-- ═══════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS claim_verifications (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    claim TEXT NOT NULL,
    status VARCHAR(20) DEFAULT 'unverified',
    reason TEXT DEFAULT '',
    source_names JSONB DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_claim_verif_article ON claim_verifications(article_id);
CREATE INDEX IF NOT EXISTS idx_claim_verif_status ON claim_verifications(status);

-- Add verification_score column to articles
ALTER TABLE articles ADD COLUMN IF NOT EXISTS verification_score VARCHAR(30);

-- ═══════════════════════════════════════════════════════════════
-- Feature 12: Multi-channel curation
-- ═══════════════════════════════════════════════════════════════
CREATE TABLE IF NOT EXISTS article_channel_routing (
    id SERIAL PRIMARY KEY,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE SET NULL,
    channel_id VARCHAR(100),
    reason TEXT DEFAULT '',
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_routing_article ON article_channel_routing(article_id);
CREATE INDEX IF NOT EXISTS idx_routing_channel ON article_channel_routing(channel_id);
