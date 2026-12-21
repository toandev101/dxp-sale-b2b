ALTER TABLE brands ADD COLUMN IF NOT EXISTS chain_confidence TEXT NOT NULL DEFAULT 'medium';
CREATE INDEX IF NOT EXISTS idx_brands_confidence ON brands (chain_confidence);
