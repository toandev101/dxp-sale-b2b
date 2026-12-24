import { pool } from "@/lib/db";

export interface NotificationSettings {
  telegram_enabled: boolean;
  telegram_bot_token: string;
  telegram_chat_id: string;
  slack_enabled: boolean;
  slack_webhook_url: string;
  email_enabled: boolean;
  resend_api_key: string;
  email_from: string;
  email_to: string;
}

export interface DemoLeadPayload {
  id?: number;
  request_id: string;
  full_name: string;
  phone?: string | null;
  email: string;
  company: string;
  business_type?: string | null;
  job_title?: string | null;
  locations?: string | null;
  notes?: string | null;
  source?: string | null;
  created_at?: string | Date;
}

export interface ChannelDispatchResult {
  channel: "telegram" | "slack" | "email";
  enabled: boolean;
  ok: boolean;
  error?: string;
}

const ENSURE_SETTINGS_TABLE_SQL = `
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
  INSERT INTO notification_settings (id) VALUES (1) ON CONFLICT (id) DO NOTHING;
`;

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function normalizePhoneDigits(raw: string | null | undefined): string {
  if (!raw) return "";
  const digits = raw.replace(/\D/g, "");
  if (digits.startsWith("84") && digits.length >= 11) {
    return "0" + digits.slice(2);
  }
  return digits;
}

export async function getNotificationSettings(): Promise<NotificationSettings> {
  await pool.query(ENSURE_SETTINGS_TABLE_SQL);
  const res = await pool.query(`SELECT * FROM notification_settings WHERE id = 1`);
  const row = res.rows[0] || {};

  // DB values take precedence; fall back to environment variables if DB fields are empty
  const telegramToken = (row.telegram_bot_token || process.env.TELEGRAM_BOT_TOKEN || "").trim();
  const telegramChatId = (row.telegram_chat_id || process.env.TELEGRAM_CHAT_ID || "").trim();
  const slackUrl = (row.slack_webhook_url || process.env.SLACK_WEBHOOK_URL || "").trim();
  const resendKey = (row.resend_api_key || process.env.RESEND_API_KEY || "").trim();
  const emailFrom = (
    row.email_from ||
    process.env.NOTIFY_EMAIL_FROM ||
    "Opero Alerts <noreply@alert.opero.vn>"
  ).trim();
  const emailTo = (
    row.email_to ||
    process.env.NOTIFY_EMAIL_TO ||
    "tony@opero.vn, vuong.tran@opero.vn"
  ).trim();

  return {
    telegram_enabled: Boolean(row.telegram_enabled || (process.env.TELEGRAM_BOT_TOKEN && process.env.TELEGRAM_CHAT_ID)),
    telegram_bot_token: telegramToken,
    telegram_chat_id: telegramChatId,
    slack_enabled: Boolean(row.slack_enabled || process.env.SLACK_WEBHOOK_URL),
    slack_webhook_url: slackUrl,
    email_enabled: Boolean(row.email_enabled || process.env.RESEND_API_KEY),
    resend_api_key: resendKey,
    email_from: emailFrom,
    email_to: emailTo,
  };
}

export async function saveNotificationSettings(
  input: Partial<NotificationSettings>
): Promise<NotificationSettings> {
  await pool.query(ENSURE_SETTINGS_TABLE_SQL);
  const current = await getNotificationSettings();

  const next: NotificationSettings = {
    telegram_enabled:
      input.telegram_enabled !== undefined ? Boolean(input.telegram_enabled) : current.telegram_enabled,
    telegram_bot_token:
      input.telegram_bot_token !== undefined
        ? input.telegram_bot_token.trim()
        : current.telegram_bot_token,
    telegram_chat_id:
      input.telegram_chat_id !== undefined
        ? input.telegram_chat_id.trim()
        : current.telegram_chat_id,
    slack_enabled:
      input.slack_enabled !== undefined ? Boolean(input.slack_enabled) : current.slack_enabled,
    slack_webhook_url:
      input.slack_webhook_url !== undefined
        ? input.slack_webhook_url.trim()
        : current.slack_webhook_url,
    email_enabled:
      input.email_enabled !== undefined ? Boolean(input.email_enabled) : current.email_enabled,
    resend_api_key:
      input.resend_api_key !== undefined ? input.resend_api_key.trim() : current.resend_api_key,
    email_from:
      input.email_from !== undefined
        ? input.email_from.trim() || "Opero Alerts <noreply@alert.opero.vn>"
        : current.email_from,
    email_to:
      input.email_to !== undefined ? input.email_to.trim() : current.email_to,
  };

  await pool.query(
    `
    UPDATE notification_settings
    SET
      telegram_enabled = $1,
      telegram_bot_token = $2,
      telegram_chat_id = $3,
      slack_enabled = $4,
      slack_webhook_url = $5,
      email_enabled = $6,
      resend_api_key = $7,
      email_from = $8,
      email_to = $9,
      updated_at = NOW()
    WHERE id = 1
    `,
    [
      next.telegram_enabled,
      next.telegram_bot_token || null,
      next.telegram_chat_id || null,
      next.slack_enabled,
      next.slack_webhook_url || null,
      next.email_enabled,
      next.resend_api_key || null,
      next.email_from,
      next.email_to,
    ]
  );

  return next;
}

async function sendTelegram(
  settings: NotificationSettings,
  lead: DemoLeadPayload,
  crmUrl: string
): Promise<ChannelDispatchResult> {
  if (!settings.telegram_enabled) {
    return { channel: "telegram", enabled: false, ok: false };
  }
  if (!settings.telegram_bot_token || !settings.telegram_chat_id) {
    return {
      channel: "telegram",
      enabled: true,
      ok: false,
      error: "Thiếu Bot Token hoặc Chat ID",
    };
  }

  const digits = normalizePhoneDigits(lead.phone);
  const zaloLine =
    digits.length >= 9
      ? `💬 Zalo: https://zalo.me/${digits}\n`
      : "";

  const lines = [
    `🔥 <b>YÊU CẦU DEMO MỚI — GỌI TRONG 5 PHÚT!</b>`,
    ``,
    `🏢 <b>Thương hiệu:</b> ${escapeHtml(lead.company)}`,
    `👤 <b>Liên hệ:</b> ${escapeHtml(lead.full_name)}${lead.job_title ? ` (${escapeHtml(lead.job_title)})` : ""}`,
    lead.phone ? `📞 <b>SĐT:</b> <code>${escapeHtml(lead.phone)}</code>` : null,
    `📧 <b>Email:</b> ${escapeHtml(lead.email)}`,
    lead.locations ? `📍 <b>Quy mô/Chi nhánh:</b> ${escapeHtml(lead.locations)}` : null,
    lead.business_type ? `🏷️ <b>Mô hình:</b> ${escapeHtml(lead.business_type)}` : null,
    lead.source ? `🌐 <b>Nguồn:</b> ${escapeHtml(lead.source)}` : null,
    lead.notes ? `📝 <b>Ghi chú:</b> ${escapeHtml(lead.notes)}` : null,
    ``,
    zaloLine ? zaloLine.trim() : null,
    `🔗 <a href="${crmUrl}">Mở Opero CRM xử lý ngay</a>`,
  ].filter((x): x is string => x !== null);

  try {
    const resp = await fetch(
      `https://api.telegram.org/bot${settings.telegram_bot_token}/sendMessage`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          chat_id: settings.telegram_chat_id,
          text: lines.join("\n"),
          parse_mode: "HTML",
          disable_web_page_preview: true,
        }),
      }
    );
    const json = (await resp.json().catch(() => ({}))) as {
      ok?: boolean;
      description?: string;
    };
    if (!resp.ok || !json.ok) {
      return {
        channel: "telegram",
        enabled: true,
        ok: false,
        error: json.description || `HTTP ${resp.status}`,
      };
    }
    return { channel: "telegram", enabled: true, ok: true };
  } catch (err) {
    return {
      channel: "telegram",
      enabled: true,
      ok: false,
      error: err instanceof Error ? err.message : "Network error",
    };
  }
}

async function sendSlack(
  settings: NotificationSettings,
  lead: DemoLeadPayload,
  crmUrl: string
): Promise<ChannelDispatchResult> {
  if (!settings.slack_enabled) {
    return { channel: "slack", enabled: false, ok: false };
  }
  if (!settings.slack_webhook_url) {
    return {
      channel: "slack",
      enabled: true,
      ok: false,
      error: "Thiếu Slack Webhook URL",
    };
  }

  const digits = normalizePhoneDigits(lead.phone);
  const fields: { type: string; text: string }[] = [
    { type: "mrkdwn", text: `*Thương hiệu:*\n${lead.company}` },
    {
      type: "mrkdwn",
      text: `*Người liên hệ:*\n${lead.full_name}${lead.job_title ? ` (${lead.job_title})` : ""}`,
    },
    { type: "mrkdwn", text: `*SĐT:*\n${lead.phone || "—"}` },
    { type: "mrkdwn", text: `*Email:*\n${lead.email}` },
  ];
  if (lead.locations) {
    fields.push({ type: "mrkdwn", text: `*Quy mô:*\n${lead.locations}` });
  }
  if (lead.source) {
    fields.push({ type: "mrkdwn", text: `*Nguồn:*\n${lead.source}` });
  }

  const actions: unknown[] = [
    {
      type: "button",
      text: { type: "plain_text", text: "Mở Opero CRM", emoji: true },
      style: "primary",
      url: crmUrl,
    },
  ];
  if (digits.length >= 9) {
    actions.push({
      type: "button",
      text: { type: "plain_text", text: "Nhắn Zalo ngay", emoji: true },
      url: `https://zalo.me/${digits}`,
    });
  }

  const blocks: unknown[] = [
    {
      type: "header",
      text: {
        type: "plain_text",
        text: "🔥 Yêu cầu Demo mới — Gọi trong 5 phút!",
        emoji: true,
      },
    },
    { type: "section", fields },
  ];

  if (lead.notes) {
    blocks.push({
      type: "section",
      text: { type: "mrkdwn", text: `*Ghi chú:*\n${lead.notes}` },
    });
  }

  blocks.push({ type: "actions", elements: actions });

  try {
    const resp = await fetch(settings.slack_webhook_url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        text: `🔥 Yêu cầu Demo mới từ ${lead.company} (${lead.full_name} - ${lead.phone || lead.email})`,
        blocks,
      }),
    });
    if (!resp.ok) {
      const txt = await resp.text().catch(() => "");
      return {
        channel: "slack",
        enabled: true,
        ok: false,
        error: txt || `HTTP ${resp.status}`,
      };
    }
    return { channel: "slack", enabled: true, ok: true };
  } catch (err) {
    return {
      channel: "slack",
      enabled: true,
      ok: false,
      error: err instanceof Error ? err.message : "Network error",
    };
  }
}

async function sendEmail(
  settings: NotificationSettings,
  lead: DemoLeadPayload,
  crmUrl: string
): Promise<ChannelDispatchResult> {
  if (!settings.email_enabled) {
    return { channel: "email", enabled: false, ok: false };
  }
  if (!settings.resend_api_key || !settings.email_to) {
    return {
      channel: "email",
      enabled: true,
      ok: false,
      error: "Thiếu Resend API Key hoặc Email nhận",
    };
  }

  const recipients = settings.email_to
    .split(/[,;\s]+/)
    .map((e) => e.trim())
    .filter((e) => e.includes("@"));

  if (recipients.length === 0) {
    return {
      channel: "email",
      enabled: true,
      ok: false,
      error: "Danh sách Email nhận không hợp lệ",
    };
  }

  const digits = normalizePhoneDigits(lead.phone);
  const zaloBtn =
    digits.length >= 9
      ? `<a href="https://zalo.me/${digits}" style="display:inline-block;margin-left:8px;padding:10px 16px;background:#0284c7;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;">Nhắn Zalo ngay</a>`
      : "";

  const html = `
    <div style="font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;max-width:560px;margin:0 auto;padding:24px;border:1px solid #e2e8f0;border-radius:12px;color:#0f172a;">
      <div style="background:#ecfdf5;color:#065f46;padding:8px 12px;border-radius:8px;font-weight:700;font-size:13px;display:inline-block;">
        🔥 YÊU CẦU DEMO MỚI — GỌI TRONG 5 PHÚT VÀNG
      </div>
      <h2 style="margin:16px 0 8px;font-size:20px;">${escapeHtml(lead.company)}</h2>
      <table style="width:100%;border-collapse:collapse;font-size:14px;margin-top:12px;">
        <tr><td style="padding:6px 0;color:#64748b;width:140px;">Người liên hệ:</td><td style="padding:6px 0;font-weight:600;">${escapeHtml(lead.full_name)}${lead.job_title ? ` (${escapeHtml(lead.job_title)})` : ""}</td></tr>
        <tr><td style="padding:6px 0;color:#64748b;">Số điện thoại:</td><td style="padding:6px 0;font-weight:600;">${lead.phone ? `<a href="tel:${digits}">${escapeHtml(lead.phone)}</a>` : "—"}</td></tr>
        <tr><td style="padding:6px 0;color:#64748b;">Email:</td><td style="padding:6px 0;">${escapeHtml(lead.email)}</td></tr>
        ${lead.locations ? `<tr><td style="padding:6px 0;color:#64748b;">Quy mô:</td><td style="padding:6px 0;">${escapeHtml(lead.locations)}</td></tr>` : ""}
        ${lead.business_type ? `<tr><td style="padding:6px 0;color:#64748b;">Mô hình:</td><td style="padding:6px 0;">${escapeHtml(lead.business_type)}</td></tr>` : ""}
        ${lead.source ? `<tr><td style="padding:6px 0;color:#64748b;">Nguồn:</td><td style="padding:6px 0;">${escapeHtml(lead.source)}</td></tr>` : ""}
        ${lead.notes ? `<tr><td style="padding:6px 0;color:#64748b;vertical-align:top;">Ghi chú:</td><td style="padding:6px 0;">${escapeHtml(lead.notes)}</td></tr>` : ""}
      </table>
      <div style="margin-top:20px;">
        <a href="${crmUrl}" style="display:inline-block;padding:10px 16px;background:#059669;color:#ffffff;text-decoration:none;border-radius:8px;font-weight:600;">Mở Opero CRM</a>
        ${zaloBtn}
      </div>
    </div>
  `;

  try {
    const resp = await fetch("https://api.resend.com/emails", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${settings.resend_api_key}`,
      },
      body: JSON.stringify({
        from: settings.email_from,
        to: recipients,
        subject: `🔥 [Opero Demo] ${lead.company} — ${lead.full_name}${lead.phone ? ` (${lead.phone})` : ""}`,
        html,
      }),
    });
    if (!resp.ok) {
      const json = (await resp.json().catch(() => ({}))) as { message?: string };
      return {
        channel: "email",
        enabled: true,
        ok: false,
        error: json.message || `HTTP ${resp.status}`,
      };
    }
    return { channel: "email", enabled: true, ok: true };
  } catch (err) {
    return {
      channel: "email",
      enabled: true,
      ok: false,
      error: err instanceof Error ? err.message : "Network error",
    };
  }
}

export async function dispatchDemoLeadAlert(
  lead: DemoLeadPayload,
  overrideSettings?: NotificationSettings
): Promise<ChannelDispatchResult[]> {
  const settings = overrideSettings || (await getNotificationSettings());
  const crmUrl = process.env.CRM_PUBLIC_URL || "https://crm.opero.vn";

  return Promise.all([
    sendTelegram(settings, lead, crmUrl),
    sendSlack(settings, lead, crmUrl),
    sendEmail(settings, lead, crmUrl),
  ]);
}

/**
 * Checks for any demo_requests inserted directly into Postgres (e.g. by opero.vn)
 * that haven't been notified yet, dispatches alerts, and marks notified_at = NOW().
 */
export async function notifyPendingDemoRequests(): Promise<{
  checked: number;
  notified: number;
  skippedNoChannel: boolean;
  details: { request_id: string; results: ChannelDispatchResult[] }[];
}> {
  const settings = await getNotificationSettings();
  const hasAnyChannel =
    (settings.telegram_enabled && Boolean(settings.telegram_bot_token && settings.telegram_chat_id)) ||
    (settings.slack_enabled && Boolean(settings.slack_webhook_url)) ||
    (settings.email_enabled && Boolean(settings.resend_api_key && settings.email_to));

  if (!hasAnyChannel) {
    return { checked: 0, notified: 0, skippedNoChannel: true, details: [] };
  }

  // Ensure notified_at column exists
  await pool.query(
    `ALTER TABLE demo_requests ADD COLUMN IF NOT EXISTS notified_at TIMESTAMPTZ;`
  );

  // Atomically claim up to 20 unnotified leads from the last 24 hours so concurrent requests never double-send
  const claimed = await pool.query<DemoLeadPayload>(
    `
    UPDATE demo_requests
    SET notified_at = NOW()
    WHERE id IN (
      SELECT id FROM demo_requests
      WHERE notified_at IS NULL
        AND created_at >= NOW() - INTERVAL '24 hours'
      ORDER BY created_at ASC
      LIMIT 20
      FOR UPDATE SKIP LOCKED
    )
    RETURNING id, request_id, full_name, phone, email, company, business_type, job_title, locations, notes, source, created_at
    `
  );

  let notified = 0;
  const details: { request_id: string; results: ChannelDispatchResult[] }[] = [];

  for (const lead of claimed.rows) {
    const results = await dispatchDemoLeadAlert(lead, settings);
    details.push({ request_id: lead.request_id, results });
    if (results.some((r) => r.ok)) {
      notified++;
    } else {
      console.error(
        `[notifications] Failed all channels for ${lead.request_id}:`,
        JSON.stringify(results)
      );
      // Revert notified_at so a failed delivery can be retried
      if (lead.id) {
        await pool.query(
          `UPDATE demo_requests SET notified_at = NULL WHERE id = $1`,
          [lead.id]
        );
      }
    }
  }

  return {
    checked: claimed.rows.length,
    notified,
    skippedNoChannel: false,
    details,
  };
}
