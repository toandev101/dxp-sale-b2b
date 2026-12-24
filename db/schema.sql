-- GrabFood / Multi-source Vietnam F&B B2B Restaurant & Chain Analytics Schema
-- Compatible with PostgreSQL 14+

CREATE TABLE IF NOT EXISTS brands (
    id SERIAL PRIMARY KEY,
    normalized_name TEXT NOT NULL UNIQUE,
    display_name TEXT NOT NULL,
    branch_count INTEGER NOT NULL DEFAULT 0,
    avg_rating NUMERIC(3, 2),
    total_votes INTEGER NOT NULL DEFAULT 0,
    cuisines TEXT[] NOT NULL DEFAULT '{}',
    cities TEXT[] NOT NULL DEFAULT '{}',
    sample_photo_url TEXT,
    -- B2B Sales Intelligence fields for Opero Ordering
    tier TEXT NOT NULL DEFAULT 'S',
    lead_score INTEGER NOT NULL DEFAULT 0,
    website TEXT,
    phone TEXT,
    ordering_status TEXT NOT NULL DEFAULT 'unknown',
    sales_status TEXT NOT NULL DEFAULT 'new',
    sales_notes TEXT,
    assigned_to_user_id INTEGER,
    next_follow_up_at DATE,
    on_grabfood BOOLEAN NOT NULL DEFAULT FALSE,
    grabfood_url TEXT,
    grabfood_branches INTEGER NOT NULL DEFAULT 0,
    on_shopeefood BOOLEAN NOT NULL DEFAULT FALSE,
    shopeefood_url TEXT,
    shopeefood_branches INTEGER NOT NULL DEFAULT 0,
    delivery_checked_at TIMESTAMPTZ,
    email TEXT,
    hotline TEXT,
    facebook_url TEXT,
    instagram_url TEXT,
    tiktok_url TEXT,
    zalo_oa_url TEXT,
    company_name TEXT,
    tax_code TEXT,
    legal_representative TEXT,
    hq_address TEXT,
    contacts_crawled_at TIMESTAMPTZ,
    s2_checked_at TIMESTAMPTZ,
    social_mst_checked_at TIMESTAMPTZ,
    data_sources TEXT[] NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS branches (
    merchant_id TEXT PRIMARY KEY,
    brand_id INTEGER NOT NULL REFERENCES brands(id) ON DELETE CASCADE,
    source TEXT NOT NULL DEFAULT 'grabfood',
    full_name TEXT NOT NULL,
    chain_name TEXT,
    branch_name TEXT,
    address TEXT,
    city TEXT,
    city_id INTEGER,
    latitude DOUBLE PRECISION,
    longitude DOUBLE PRECISION,
    rating NUMERIC(3, 2),
    vote_count INTEGER NOT NULL DEFAULT 0,
    cuisines TEXT[] NOT NULL DEFAULT '{}',
    phone TEXT,
    website TEXT,
    photo_url TEXT,
    grab_url TEXT,
    raw_payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS import_runs (
    id SERIAL PRIMARY KEY,
    source_name TEXT NOT NULL,
    total_records INTEGER NOT NULL DEFAULT 0,
    upserted_branches INTEGER NOT NULL DEFAULT 0,
    brands_affected INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    full_name TEXT,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'sale',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS demo_requests (
    id SERIAL PRIMARY KEY,
    request_id TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL,
    phone TEXT,
    email TEXT NOT NULL,
    company TEXT NOT NULL,
    business_type TEXT,
    job_title TEXT,
    locations TEXT,
    notes TEXT,
    source TEXT,
    status TEXT NOT NULL DEFAULT 'new',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Ensure B2B columns exist when upgrading an existing database
ALTER TABLE brands ADD COLUMN IF NOT EXISTS tier TEXT NOT NULL DEFAULT 'S';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS lead_score INTEGER NOT NULL DEFAULT 0;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS website TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS ordering_status TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS sales_status TEXT NOT NULL DEFAULT 'new';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS sales_notes TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS tech_stack TEXT;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS chain_confidence TEXT NOT NULL DEFAULT 'medium';
ALTER TABLE brands ADD COLUMN IF NOT EXISTS assigned_to_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE brands ADD COLUMN IF NOT EXISTS data_sources TEXT[] NOT NULL DEFAULT '{}';

ALTER TABLE branches ADD COLUMN IF NOT EXISTS source TEXT NOT NULL DEFAULT 'grabfood';
ALTER TABLE branches ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE branches ADD COLUMN IF NOT EXISTS website TEXT;

CREATE INDEX IF NOT EXISTS idx_brands_branch_count ON brands (branch_count DESC, total_votes DESC);
CREATE INDEX IF NOT EXISTS idx_brands_display_name ON brands (display_name);
CREATE INDEX IF NOT EXISTS idx_brands_tier_score ON brands (tier, lead_score DESC);
CREATE INDEX IF NOT EXISTS idx_brands_sales_status ON brands (sales_status);
CREATE INDEX IF NOT EXISTS idx_brands_confidence ON brands (chain_confidence);
CREATE INDEX IF NOT EXISTS idx_brands_assigned_to ON brands (assigned_to_user_id);
CREATE INDEX IF NOT EXISTS idx_branches_brand_id ON branches (brand_id);
CREATE INDEX IF NOT EXISTS idx_branches_city ON branches (city);
CREATE INDEX IF NOT EXISTS idx_branches_source ON branches (source);
