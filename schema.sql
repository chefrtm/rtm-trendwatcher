-- Trendwatcher schema
-- Applied: 2026-04-23 (initial)
-- Database: rtm
-- Schema: trendwatch (isolated from other apps like linkedin, outreach, etc.)

CREATE SCHEMA IF NOT EXISTS trendwatch;

-- Items: individual content signals collected from sources
CREATE TABLE IF NOT EXISTS trendwatch.items (
    id          BIGSERIAL PRIMARY KEY,
    source      TEXT NOT NULL,           -- 'hn', 'reddit:r/SaaS', 'bluesky', 'rss:importai', 'manual_tg_screenshot', 'manual_tg_reel'
    url         TEXT,                    -- URL of original content
    author      TEXT,
    title       TEXT,
    text        TEXT,                    -- body, transcript, description
    score       INTEGER,                 -- popularity signal (points, upvotes, likes)
    posted_at   TIMESTAMPTZ,             -- when item was created at source
    hash        TEXT NOT NULL UNIQUE,    -- dedup key: sha256(url) or sha256(author+title+text[:200])
    pillar      TEXT,                    -- 'daily_work' | 'smb_ops' | 'futures'; filled by curator (A.4)
    raw         JSONB,                   -- original API response for debugging/re-parsing
    seen_at     TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_items_source      ON trendwatch.items(source);
CREATE INDEX IF NOT EXISTS idx_items_seen_at     ON trendwatch.items(seen_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_score       ON trendwatch.items(score DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_items_pillar      ON trendwatch.items(pillar) WHERE pillar IS NOT NULL;

-- Sources: runtime configuration of what we're collecting
-- Lets us add/disable sources without code changes
CREATE TABLE IF NOT EXISTS trendwatch.sources (
    id          SERIAL PRIMARY KEY,
    slug        TEXT NOT NULL UNIQUE,    -- 'hn', 'reddit_saas', 'bluesky_ai', 'rss_importai'
    kind        TEXT NOT NULL,           -- 'hn' | 'reddit' | 'bluesky' | 'rss' | 'manual'
    config      JSONB NOT NULL,          -- kind-specific (subreddit name, RSS URL, query, etc.)
    pillar_hint TEXT,                    -- optional pillar bias for items from this source
    enabled     BOOLEAN NOT NULL DEFAULT TRUE,
    last_run_at TIMESTAMPTZ,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Digests: daily curator output (for history / analytics)
CREATE TABLE IF NOT EXISTS trendwatch.digests (
    id            BIGSERIAL PRIMARY KEY,
    generated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    items_ids     BIGINT[] NOT NULL,     -- IDs of items included in digest
    raw_output    TEXT NOT NULL,         -- LLM output verbatim
    delivered_tg  BOOLEAN DEFAULT FALSE
);
