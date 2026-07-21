-- Enable pgvector
CREATE EXTENSION IF NOT EXISTS vector;

-- Sources
CREATE TABLE IF NOT EXISTS sources (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL,
    rss_url TEXT UNIQUE,
    topic TEXT DEFAULT 'general',
    lang TEXT DEFAULT 'ru',
    active BOOLEAN DEFAULT TRUE,
    credibility_tier INTEGER DEFAULT 3,
    trust_score FLOAT DEFAULT 0.7,
    category TEXT,
    notes TEXT,
    last_fetched TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Migration: ensure credibility_tier column exists (for existing databases)
DO $$ BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'sources' AND column_name = 'credibility_tier'
    ) THEN
        ALTER TABLE sources ADD COLUMN credibility_tier INTEGER DEFAULT 3;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'sources' AND column_name = 'trust_score'
    ) THEN
        ALTER TABLE sources ADD COLUMN trust_score FLOAT DEFAULT 0.7;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'articles' AND column_name = 'source_tier'
    ) THEN
        ALTER TABLE articles ADD COLUMN source_tier INTEGER DEFAULT 3;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'articles' AND column_name = 'publish_priority'
    ) THEN
        ALTER TABLE articles ADD COLUMN publish_priority INTEGER DEFAULT 5;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'articles' AND column_name = 'scheduled_publish_at'
    ) THEN
        ALTER TABLE articles ADD COLUMN scheduled_publish_at TIMESTAMP;
    END IF;
END $$;

-- Articles
CREATE TABLE IF NOT EXISTS articles (
    id SERIAL PRIMARY KEY,
    source_id INTEGER REFERENCES sources(id),
    url TEXT UNIQUE NOT NULL,
    title TEXT,
    content_raw TEXT,
    content_clean TEXT,
    summary TEXT,
    image_url TEXT,
    published_at TIMESTAMP,
    language TEXT DEFAULT 'ru',
    source_tier INTEGER DEFAULT 3,

    -- Фаза 1: статусы
    is_duplicate BOOLEAN DEFAULT FALSE,
    duplicate_of INTEGER REFERENCES articles(id),
    posted BOOLEAN DEFAULT FALSE,

    -- Фаза 2: эмбеддинги
    embedding VECTOR(1536),

    -- Фаза 3: генерация + одобрение
    approval_status TEXT DEFAULT 'auto',
    generated_post_text TEXT,
    approval_deadline TIMESTAMP,
    validation_issues TEXT,

    -- Кластеризация
    event_cluster_id INTEGER,
    is_canonical BOOLEAN DEFAULT FALSE,

    -- Publisher queue
    publish_priority INTEGER DEFAULT 5,
    scheduled_publish_at TIMESTAMP,

    processed_at TIMESTAMP DEFAULT NOW(),
    published_at_tg TIMESTAMP
);

-- Indexes
CREATE INDEX IF NOT EXISTS idx_articles_url ON articles(url);
CREATE INDEX IF NOT EXISTS idx_articles_status ON articles(approval_status);
CREATE INDEX IF NOT EXISTS idx_articles_posted ON articles(posted);
CREATE INDEX IF NOT EXISTS idx_articles_published ON articles(published_at);
CREATE INDEX IF NOT EXISTS idx_articles_source ON articles(source_id);
CREATE INDEX IF NOT EXISTS idx_articles_cluster ON articles(event_cluster_id);

-- Moderation settings (singleton row id=1)
CREATE TABLE IF NOT EXISTS moderation_settings (
    id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    auto_moderation_enabled BOOLEAN DEFAULT FALSE,
    auto_moderation_min_tier INTEGER DEFAULT 3,
    preview_mode_enabled BOOLEAN DEFAULT TRUE,
    default_style_id INTEGER REFERENCES styles(id) ON DELETE SET NULL,
    updated_at TIMESTAMP DEFAULT NOW()
);
INSERT INTO moderation_settings (id) VALUES (1) ON CONFLICT DO NOTHING;

-- pgvector index (IVFFlat for cosine similarity)
CREATE INDEX IF NOT EXISTS idx_articles_embedding
    ON articles USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

-- Topics (Фаза мульти-каналов)
CREATE TABLE IF NOT EXISTS topics (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    channel_id TEXT,
    keywords TEXT,
    priority INTEGER DEFAULT 5,
    active BOOLEAN DEFAULT TRUE,
    style_id INTEGER REFERENCES styles(id) ON DELETE SET NULL
);

-- Article ↔ Topics mapping
CREATE TABLE IF NOT EXISTS article_topics (
    article_id INTEGER REFERENCES articles(id) ON DELETE CASCADE,
    topic_id INTEGER REFERENCES topics(id) ON DELETE CASCADE,
    PRIMARY KEY (article_id, topic_id)
);

-- Styles (Фаза стилей генерации)
CREATE TABLE IF NOT EXISTS styles (
    id SERIAL PRIMARY KEY,
    name TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    prompt_template TEXT NOT NULL,
    temperature REAL DEFAULT 0.3,
    max_tokens INTEGER DEFAULT 1100,
    editorial_rules TEXT,
    description TEXT,
    version INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);
