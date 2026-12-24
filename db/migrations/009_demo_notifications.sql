-- Instant Demo Request Notifications (Telegram / Slack / Email)
CREATE TABLE IF NOT EXISTS notification_settings (
    id INTEGER PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    telegram_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    telegram_bot_token TEXT,
    telegram_chat_id TEXT,
    slack_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    slack_webhook_url TEXT,
    email_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    resend_api_key TEXT,
    email_from TEXT DEFAULT 'Opero Alerts <noreply@alert.opero.vn>',
    email_to TEXT DEFAULT 'tony@opero.vn, vuong.tran@opero.vn',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

INSERT INTO notification_settings (id)
VALUES (1)
ON CONFLICT (id) DO NOTHING;

-- Track whether a demo_request has already triggered an instant alert (prevents duplicates)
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

ALTER TABLE demo_requests
    ADD COLUMN IF NOT EXISTS notified_at TIMESTAMPTZ;

-- Mark existing historical demo requests as already notified so enabling alerts won't spam old leads
UPDATE demo_requests
SET notified_at = COALESCE(notified_at, created_at)
WHERE notified_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_demo_requests_unnotified
    ON demo_requests (created_at DESC)
    WHERE notified_at IS NULL;
