-- Add sales follow-up date for daily call reminders and overdue tracking
ALTER TABLE brands
    ADD COLUMN IF NOT EXISTS next_follow_up_at DATE;

CREATE INDEX IF NOT EXISTS idx_brands_next_follow_up_at
    ON brands (next_follow_up_at)
    WHERE next_follow_up_at IS NOT NULL;
