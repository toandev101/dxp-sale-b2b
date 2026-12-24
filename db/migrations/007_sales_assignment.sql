ALTER TABLE brands ADD COLUMN IF NOT EXISTS assigned_to_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL;
CREATE INDEX IF NOT EXISTS idx_brands_assigned_to ON brands (assigned_to_user_id);
