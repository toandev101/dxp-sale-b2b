-- Deep B2B Contact & Legal Entity Enrichment (Website Contact Crawler)
ALTER TABLE brands
    ADD COLUMN IF NOT EXISTS email TEXT,
    ADD COLUMN IF NOT EXISTS hotline TEXT,
    ADD COLUMN IF NOT EXISTS facebook_url TEXT,
    ADD COLUMN IF NOT EXISTS instagram_url TEXT,
    ADD COLUMN IF NOT EXISTS tiktok_url TEXT,
    ADD COLUMN IF NOT EXISTS zalo_oa_url TEXT,
    ADD COLUMN IF NOT EXISTS company_name TEXT,
    ADD COLUMN IF NOT EXISTS tax_code TEXT,
    ADD COLUMN IF NOT EXISTS contacts_crawled_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_brands_email ON brands (email) WHERE email IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brands_tax_code ON brands (tax_code) WHERE tax_code IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_brands_contacts_crawled ON brands (contacts_crawled_at);
