-- Add Legal Representative (CEO / Founder) and HQ Address for B2B decision-maker outreach
ALTER TABLE brands
    ADD COLUMN IF NOT EXISTS legal_representative TEXT,
    ADD COLUMN IF NOT EXISTS hq_address TEXT,
    ADD COLUMN IF NOT EXISTS social_mst_checked_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_brands_legal_rep ON brands (legal_representative) WHERE legal_representative IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brands_social_mst_checked ON brands (social_mst_checked_at);
