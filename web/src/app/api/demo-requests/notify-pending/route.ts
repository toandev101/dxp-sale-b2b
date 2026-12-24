import { NextRequest, NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import { notifyPendingDemoRequests } from "@/lib/notifications";

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, x-webhook-secret",
};

export async function OPTIONS() {
  return new NextResponse(null, { status: 204, headers: CORS_HEADERS });
}

async function authorize(request: NextRequest): Promise<{ ok: boolean; isAdmin: boolean }> {
  const user = await getSessionUser();
  if (user) {
    return { ok: true, isAdmin: user.role === "admin" };
  }

  const secret = process.env.CRON_SECRET || process.env.DEMO_WEBHOOK_SECRET;
  const authHeader = request.headers.get("authorization") || "";
  const webhookHeader = request.headers.get("x-webhook-secret") || "";

  if (secret) {
    if (authHeader === `Bearer ${secret}` || webhookHeader === secret) {
      return { ok: true, isAdmin: false };
    }
    return { ok: false, isAdmin: false };
  }

  // When no CRON_SECRET / DEMO_WEBHOOK_SECRET is configured, allow safe non-PII trigger (e.g. from opero.vn)
  return { ok: true, isAdmin: false };
}

async function handle(request: NextRequest) {
  try {
    const auth = await authorize(request);
    if (!auth.ok) {
      return NextResponse.json(
        { error: "Unauthorized" },
        { status: 401, headers: CORS_HEADERS }
      );
    }

    const result = await notifyPendingDemoRequests();
    return NextResponse.json(
      {
        ok: true,
        checked: result.checked,
        notified: result.notified,
        skippedNoChannel: result.skippedNoChannel,
        ...(auth.isAdmin ? { details: result.details } : {}),
      },
      { headers: CORS_HEADERS }
    );
  } catch (err) {
    console.error("[api/demo-requests/notify-pending] error:", err);
    return NextResponse.json(
      { error: "Failed to notify pending demo requests" },
      { status: 500, headers: CORS_HEADERS }
    );
  }
}

export async function GET(request: NextRequest) {
  return handle(request);
}

export async function POST(request: NextRequest) {
  return handle(request);
}
