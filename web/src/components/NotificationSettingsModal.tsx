"use client";

import { useEffect, useState } from "react";
import {
  Bell,
  Check,
  Copy,
  Mail,
  MessageSquare,
  Send,
  X,
} from "lucide-react";

interface NotificationSettingsModalProps {
  open: boolean;
  onClose: () => void;
}

interface LoadedSettings {
  telegram_enabled: boolean;
  telegram_bot_token_masked: string;
  telegram_has_token: boolean;
  telegram_chat_id: string;
  slack_enabled: boolean;
  slack_webhook_url_masked: string;
  slack_has_webhook: boolean;
  email_enabled: boolean;
  resend_api_key_masked: string;
  email_has_key: boolean;
  email_from: string;
  email_to: string;
}

interface TestResult {
  channel: "telegram" | "slack" | "email";
  enabled: boolean;
  ok: boolean;
  error?: string;
}

export function NotificationSettingsModal({
  open,
  onClose,
}: NotificationSettingsModalProps) {
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [testing, setTesting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [testResults, setTestResults] = useState<TestResult[] | null>(null);

  const [webhookUrl, setWebhookUrl] = useState("https://crm.opero.vn/api/demo-requests");
  const [copiedWebhook, setCopiedWebhook] = useState(false);

  const [telegramEnabled, setTelegramEnabled] = useState(false);
  const [telegramToken, setTelegramToken] = useState("");
  const [telegramTokenMasked, setTelegramTokenMasked] = useState("");
  const [telegramChatId, setTelegramChatId] = useState("");

  const [slackEnabled, setSlackEnabled] = useState(false);
  const [slackWebhookUrl, setSlackWebhookUrl] = useState("");
  const [slackWebhookMasked, setSlackWebhookMasked] = useState("");

  const [emailEnabled, setEmailEnabled] = useState(false);
  const [resendApiKey, setResendApiKey] = useState("");
  const [resendKeyMasked, setResendKeyMasked] = useState("");
  const [emailFrom, setEmailFrom] = useState("Opero Alerts <noreply@alert.opero.vn>");
  const [emailTo, setEmailTo] = useState("tony@opero.vn, vuong.tran@opero.vn");

  useEffect(() => {
    if (!open) return;
    setLoading(true);
    setError(null);
    setSavedMsg(null);
    setTestResults(null);
    setTelegramToken("");
    setSlackWebhookUrl("");
    setResendApiKey("");

    fetch("/api/settings/notifications")
      .then((res) => res.json().then((d) => ({ ok: res.ok, d })))
      .then(({ ok, d }) => {
        if (!ok) {
          setError(d.error || "Không thể tải cấu hình cảnh báo");
          return;
        }
        const s: LoadedSettings = d.settings;
        setTelegramEnabled(s.telegram_enabled);
        setTelegramTokenMasked(s.telegram_bot_token_masked || "");
        setTelegramChatId(s.telegram_chat_id || "");
        setSlackEnabled(s.slack_enabled);
        setSlackWebhookMasked(s.slack_webhook_url_masked || "");
        setEmailEnabled(s.email_enabled);
        setResendKeyMasked(s.resend_api_key_masked || "");
        setEmailFrom(s.email_from || "Opero Alerts <noreply@alert.opero.vn>");
        setEmailTo(s.email_to || "tony@opero.vn, vuong.tran@opero.vn");
        if (d.webhookUrl) setWebhookUrl(d.webhookUrl);
      })
      .catch(() => setError("Lỗi kết nối server"))
      .finally(() => setLoading(false));
  }, [open]);

  if (!open) return null;

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setSavedMsg(null);
    try {
      const res = await fetch("/api/settings/notifications", {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          telegram_enabled: telegramEnabled,
          telegram_bot_token: telegramToken,
          telegram_chat_id: telegramChatId,
          slack_enabled: slackEnabled,
          slack_webhook_url: slackWebhookUrl,
          email_enabled: emailEnabled,
          resend_api_key: resendApiKey,
          email_from: emailFrom,
          email_to: emailTo,
        }),
      });
      const json = await res.json();
      if (!res.ok) {
        setError(json.error || "Lưu thất bại");
        return;
      }
      const s: LoadedSettings = json.settings;
      setTelegramToken("");
      setTelegramTokenMasked(s.telegram_bot_token_masked || "");
      setSlackWebhookUrl("");
      setSlackWebhookMasked(s.slack_webhook_url_masked || "");
      setResendApiKey("");
      setResendKeyMasked(s.resend_api_key_masked || "");
      setSavedMsg("Đã lưu cấu hình cảnh báo thành công!");
    } catch {
      setError("Không thể kết nối server");
    } finally {
      setSaving(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setError(null);
    setTestResults(null);
    try {
      const res = await fetch("/api/settings/notifications", { method: "POST" });
      const json = await res.json();
      if (!res.ok) {
        setError(json.error || "Gửi test thất bại");
        return;
      }
      setTestResults(json.results || []);
    } catch {
      setError("Không thể gửi tin nhắn test");
    } finally {
      setTesting(false);
    }
  };

  const handleCopyWebhook = async () => {
    try {
      await navigator.clipboard.writeText(webhookUrl);
      setCopiedWebhook(true);
      setTimeout(() => setCopiedWebhook(false), 2000);
    } catch {
      // ignore
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs">
      <div className="max-h-[90vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="sticky top-0 z-10 flex items-center justify-between border-b border-slate-200 bg-white px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
              <Bell className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-slate-900">
                Cảnh báo Yêu cầu Demo tức thì (5 phút vàng)
              </h2>
              <p className="text-xs text-slate-500">
                Tự động bắn thông báo Telegram / Slack / Email ngay khi có khách đăng ký Demo mới
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <form onSubmit={handleSave} className="space-y-5 p-6">
          {loading ? (
            <div className="py-8 text-center text-sm text-slate-500">
              Đang tải cấu hình...
            </div>
          ) : (
            <>
              {error && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-medium text-rose-700">
                  {error}
                </div>
              )}
              {savedMsg && (
                <div className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-xs font-medium text-emerald-700">
                  {savedMsg}
                </div>
              )}

              {/* Telegram */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Send className="h-4 w-4 text-sky-600" />
                    <span className="text-sm font-semibold text-slate-900">
                      Telegram Bot (Khuyên dùng — Nhanh &amp; Miễn phí)
                    </span>
                  </div>
                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                    <input
                      type="checkbox"
                      checked={telegramEnabled}
                      onChange={(e) => setTelegramEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                    />
                    Bật
                  </label>
                </div>
                <p className="mt-1 text-[11px] text-slate-500">
                  Tạo bot tại <code>@BotFather</code> để lấy Token, thêm bot vào nhóm Sales và lấy <code>Chat ID</code> (vd: <code>-1001234567890</code>).
                </p>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      Bot Token {telegramTokenMasked && <span className="text-emerald-600">({telegramTokenMasked})</span>}
                    </label>
                    <input
                      type="password"
                      value={telegramToken}
                      onChange={(e) => setTelegramToken(e.target.value)}
                      placeholder={telegramTokenMasked ? "Để trống để giữ nguyên token cũ" : "123456:ABC-DEF..."}
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      Chat ID / Group ID
                    </label>
                    <input
                      type="text"
                      value={telegramChatId}
                      onChange={(e) => setTelegramChatId(e.target.value)}
                      placeholder="-1001234567890"
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                </div>
              </div>

              {/* Slack */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <MessageSquare className="h-4 w-4 text-violet-600" />
                    <span className="text-sm font-semibold text-slate-900">
                      Slack Incoming Webhook
                    </span>
                  </div>
                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                    <input
                      type="checkbox"
                      checked={slackEnabled}
                      onChange={(e) => setSlackEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                    />
                    Bật
                  </label>
                </div>
                <div className="mt-3">
                  <label className="block text-xs font-medium text-slate-700">
                    Webhook URL {slackWebhookMasked && <span className="text-emerald-600">({slackWebhookMasked})</span>}
                  </label>
                  <input
                    type="password"
                    value={slackWebhookUrl}
                    onChange={(e) => setSlackWebhookUrl(e.target.value)}
                    placeholder={
                      slackWebhookMasked
                        ? "Để trống để giữ nguyên URL cũ"
                        : "https://hooks.slack.com/services/T000/B000/XXXX"
                    }
                    className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                  />
                </div>
              </div>

              {/* Email (Resend) */}
              <div className="rounded-xl border border-slate-200 p-4">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Mail className="h-4 w-4 text-emerald-600" />
                    <span className="text-sm font-semibold text-slate-900">
                      Email tức thì (Resend API)
                    </span>
                  </div>
                  <label className="inline-flex cursor-pointer items-center gap-2 text-xs font-semibold text-slate-700">
                    <input
                      type="checkbox"
                      checked={emailEnabled}
                      onChange={(e) => setEmailEnabled(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-emerald-600 focus:ring-emerald-500"
                    />
                    Bật
                  </label>
                </div>
                <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      Resend API Key {resendKeyMasked && <span className="text-emerald-600">({resendKeyMasked})</span>}
                    </label>
                    <input
                      type="password"
                      value={resendApiKey}
                      onChange={(e) => setResendApiKey(e.target.value)}
                      placeholder={resendKeyMasked ? "Để trống để giữ nguyên key cũ" : "re_xxxxxxxxx"}
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      Email gửi đi (From)
                    </label>
                    <input
                      type="text"
                      value={emailFrom}
                      onChange={(e) => setEmailFrom(e.target.value)}
                      placeholder="Opero Alerts <noreply@alert.opero.vn>"
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                  <div className="sm:col-span-2">
                    <label className="block text-xs font-medium text-slate-700">
                      Email nhận thông báo (cách nhau bằng dấu phẩy)
                    </label>
                    <input
                      type="text"
                      value={emailTo}
                      onChange={(e) => setEmailTo(e.target.value)}
                      placeholder="tony@opero.vn, vuong.tran@opero.vn"
                      className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                    />
                  </div>
                </div>
              </div>

              {/* Webhook Info */}
              <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs text-slate-600">
                <div className="font-semibold text-slate-800">
                  Endpoint nhận Lead trực tiếp từ opero.vn (POST Webhook):
                </div>
                <div className="mt-1.5 flex items-center gap-2">
                  <code className="flex-1 truncate rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] text-slate-800">
                    POST {webhookUrl}
                  </code>
                  <button
                    type="button"
                    onClick={handleCopyWebhook}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                  >
                    {copiedWebhook ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
                    {copiedWebhook ? "Đã copy" : "Copy"}
                  </button>
                </div>
              </div>

              {/* Test results */}
              {testResults && (
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                  <div className="mb-2 text-xs font-semibold text-slate-800">
                    Kết quả gửi tin nhắn thử:
                  </div>
                  <div className="space-y-1.5 text-xs">
                    {testResults.map((r) => (
                      <div key={r.channel} className="flex items-center justify-between">
                        <span className="font-medium uppercase text-slate-700">{r.channel}</span>
                        {!r.enabled ? (
                          <span className="text-slate-400">Đang tắt</span>
                        ) : r.ok ? (
                          <span className="font-semibold text-emerald-700">✓ Gửi thành công</span>
                        ) : (
                          <span className="font-semibold text-rose-600">✗ Lỗi: {r.error}</span>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Actions */}
              <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 pt-4">
                <button
                  type="button"
                  onClick={handleTest}
                  disabled={testing || saving}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-amber-300 bg-amber-50 px-4 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100 disabled:opacity-50"
                >
                  <Bell className="h-3.5 w-3.5" />
                  {testing ? "Đang gửi test..." : "Gửi tin nhắn thử (Test)"}
                </button>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={onClose}
                    className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    Đóng
                  </button>
                  <button
                    type="submit"
                    disabled={saving}
                    className="rounded-xl bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-emerald-700 disabled:opacity-50"
                  >
                    {saving ? "Đang lưu..." : "Lưu cấu hình"}
                  </button>
                </div>
              </div>
            </>
          )}
        </form>
      </div>
    </div>
  );
}
