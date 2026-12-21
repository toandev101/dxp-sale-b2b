-- Idempotent migration: Add B2B Sales Intelligence & Multi-source columns
ALTER TABLE brands ADD COLUMN IF NOT EXISTS tier TEXT NOT NULL DEFAULT 'S';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS lead_score INTEGER NOT NULL DEFAULT 0;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS website TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS ordering_status TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS sales_status TEXT NOT NULL DEFAULT 'new';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS sales_notes TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS data_sources TEXT[] NOT NULL DEFAULT '{}';

ALTER TABLE branches ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'grabfood';
ALTER TABLE branches ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE branches ADD COLUMN IF NOT EXISTS website TEXT;

CREATE INDEX IF NOT EXISTS idx_brands_tier_score ON brands (tier, lead_score DESC);
CREATE INDEX IF NOT EXISTS idx_brands_sales_status ON brands (sales_status);
CREATE INDEX IF NOT EXISTS idx_branches_source ON branches (source);
