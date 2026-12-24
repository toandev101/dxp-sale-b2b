import { NextRequest, NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import {
  dispatchDemoLeadAlert,
  getNotificationSettings,
  saveNotificationSettings,
} from "@/lib/notifications";

function maskSecret(val: string): string {
  if (!val) return "";
  if (val.length <= 8) return "••••••••";
  return `${val.slice(0, 4)}••••${val.slice(-4)}`;
}

async function requireAdmin() {
  const user = await getSessionUser();
  if (!user) {
    return { error: NextResponse.json({ error: "Chưa đăng nhập" }, { status: 401 }) };
  }
  if (user.role !== "admin") {
    return {
      error: NextResponse.json(
        { error: "Chỉ Admin mới có quyền cấu hình cảnh báo" },
        { status: 403 }
      ),
    };
  }
  return { user };
}

export async function GET() {
  try {
    const auth = await requireAdmin();
    if (auth.error) return auth.error;

    const s = await getNotificationSettings();
    return NextResponse.json({
      settings: {
        telegram_enabled: s.telegram_enabled,
        telegram_bot_token_masked: maskSecret(s.telegram_bot_token),
        telegram_has_token: Boolean(s.telegram_bot_token),
        telegram_chat_id: s.telegram_chat_id,
        slack_enabled: s.slack_enabled,
        slack_webhook_url_masked: maskSecret(s.slack_webhook_url),
        slack_has_webhook: Boolean(s.slack_webhook_url),
        email_enabled: s.email_enabled,
        resend_api_key_masked: maskSecret(s.resend_api_key),
        email_has_key: Boolean(s.resend_api_key),
        email_from: s.email_from,
        email_to: s.email_to,
      },
      webhookUrl: `${process.env.CRM_PUBLIC_URL || "https://crm.opero.vn"}/api/demo-requests`,
      cronUrl: `${process.env.CRM_PUBLIC_URL || "https://crm.opero.vn"}/api/demo-requests/notify-pending`,
    });
  } catch (err) {
    console.error("[api/settings/notifications] GET error:", err);
    return NextResponse.json(
      { error: "Không thể tải cấu hình cảnh báo" },
      { status: 500 }
    );
  }
}

export async function PUT(request: NextRequest) {
  try {
    const auth = await requireAdmin();
    if (auth.error) return auth.error;

    const body = (await request.json()) as Record<string, unknown>;
    const patch: Record<string, unknown> = {};

    if (typeof body.telegram_enabled === "boolean") {
      patch.telegram_enabled = body.telegram_enabled;
    }
    if (typeof body.telegram_bot_token === "string" && body.telegram_bot_token.trim() !== "") {
      patch.telegram_bot_token = body.telegram_bot_token;
    }
    if (typeof body.telegram_chat_id === "string") {
      patch.telegram_chat_id = body.telegram_chat_id;
    }

    if (typeof body.slack_enabled === "boolean") {
      patch.slack_enabled = body.slack_enabled;
    }
    if (typeof body.slack_webhook_url === "string" && body.slack_webhook_url.trim() !== "") {
      patch.slack_webhook_url = body.slack_webhook_url;
    }

    if (typeof body.email_enabled === "boolean") {
      patch.email_enabled = body.email_enabled;
    }
    if (typeof body.resend_api_key === "string" && body.resend_api_key.trim() !== "") {
      patch.resend_api_key = body.resend_api_key;
    }
    if (typeof body.email_from === "string") {
      patch.email_from = body.email_from;
    }
    if (typeof body.email_to === "string") {
      patch.email_to = body.email_to;
    }

    await saveNotificationSettings(patch);
    const updated = await getNotificationSettings();

    return NextResponse.json({
      ok: true,
      settings: {
        telegram_enabled: updated.telegram_enabled,
        telegram_bot_token_masked: maskSecret(updated.telegram_bot_token),
        telegram_has_token: Boolean(updated.telegram_bot_token),
        telegram_chat_id: updated.telegram_chat_id,
        slack_enabled: updated.slack_enabled,
        slack_webhook_url_masked: maskSecret(updated.slack_webhook_url),
        slack_has_webhook: Boolean(updated.slack_webhook_url),
        email_enabled: updated.email_enabled,
        resend_api_key_masked: maskSecret(updated.resend_api_key),
        email_has_key: Boolean(updated.resend_api_key),
        email_from: updated.email_from,
        email_to: updated.email_to,
      },
    });
  } catch (err) {
    console.error("[api/settings/notifications] PUT error:", err);
    return NextResponse.json(
      { error: "Không thể lưu cấu hình cảnh báo" },
      { status: 500 }
    );
  }
}

export async function POST() {
  try {
    const auth = await requireAdmin();
    if (auth.error) return auth.error;

    const results = await dispatchDemoLeadAlert({
      request_id: `TEST-${Date.now()}`,
      full_name: "Nguyễn Văn A (Tin nhắn thử)",
      phone: "0909 123 456",
      email: "test@chuoi-fnb.vn",
      company: "Chuỗi Trà Sữa Demo (Test Alert)",
      business_type: "enterprise",
      job_title: "Chủ chuỗi / CEO",
      locations: "5 chi nhánh tại TP.HCM",
      notes: "Đây là tin nhắn kiểm tra kết nối cảnh báo từ Opero CRM.",
      source: "crm_test_button",
    });

    return NextResponse.json({ ok: true, results });
  } catch (err) {
    console.error("[api/settings/notifications] POST test error:", err);
    return NextResponse.json(
      { error: "Không thể gửi tin nhắn thử" },
      { status: 500 }
    );
  }
}
