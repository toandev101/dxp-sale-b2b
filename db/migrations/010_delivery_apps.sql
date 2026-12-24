-- Delivery App Presence Enrichment (GrabFood & ShopeeFood via Google Search Index)
ALTER TABLE brands
    ADD COLUMN IF NOT EXISTS on_grabfood BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS grabfood_url TEXT,
    ADD COLUMN IF NOT EXISTS grabfood_branches INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS on_shopeefood BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN IF NOT EXISTS shopeefood_url TEXT,
    ADD COLUMN IF NOT EXISTS shopeefood_branches INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS delivery_checked_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_brands_on_grabfood ON brands (on_grabfood) WHERE on_grabfood = TRUE;
CREATE INDEX IF NOT EXISTS idx_brands_on_shopeefood ON brands (on_shopeefood) WHERE on_shopeefood = TRUE;
CREATE INDEX IF NOT EXISTS idx_brands_delivery_checked ON brands (delivery_checked_at);
