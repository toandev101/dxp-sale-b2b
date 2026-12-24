-- Track which 2-branch (S2) brands have already been checked via Google Text Search
ALTER TABLE brands
    ADD COLUMN IF NOT EXISTS s2_checked_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_brands_s2_unchecked
    ON brands (branch_count)
    WHERE branch_count = 2 AND s2_checked_at IS NULL;
