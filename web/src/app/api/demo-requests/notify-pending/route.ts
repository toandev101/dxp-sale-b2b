import { NextRequest, NextResponse } from "next/server";
import { getSessionUser } from "@/lib/auth";
import { notifyPendingDemoRequests } from "@/lib/notifications";

async function authorize(request: NextRequest): Promise<boolean> {
  const cronSecret = process.env.CRON_SECRET || process.env.DEMO_WEBHOOK_SECRET;
  const authHeader = request.headers.get("authorization") || "";
  const webhookHeader = request.headers.get("x-webhook-secret") || "";

  if (cronSecret) {
    if (authHeader === `Bearer ${cronSecret}` || webhookHeader === cronSecret) {
      return true;
    }
  }

  // Also allow logged-in CRM users (or Vercel Cron if no CRON_SECRET is set)
  const user = await getSessionUser();
  if (user) return true;

  if (!cronSecret && request.headers.get("x-vercel-cron")) {
    return true;
  }

  return false;
}

async function handle(request: NextRequest) {
  try {
    if (!(await authorize(request))) {
      return NextResponse.json({ error: "Unauthorized" }, { status: 401 });
    }

    const result = await notifyPendingDemoRequests();
    return NextResponse.json({ ok: true, ...result });
  } catch (err) {
    console.error("[api/demo-requests/notify-pending] error:", err);
    return NextResponse.json(
      { error: "Failed to notify pending demo requests" },
      { status: 500 }
    );
  }
}

export async function GET(request: NextRequest) {
  return handle(request);
}

export async function POST(request: NextRequest) {
  return handle(request);
}
