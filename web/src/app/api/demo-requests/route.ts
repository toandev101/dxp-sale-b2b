import crypto from "crypto";
import { after, NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import {
  dispatchDemoLeadAlert,
  notifyPendingDemoRequests,
} from "@/lib/notifications";

const ENSURE_TABLE_SQL = `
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
    notified_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );
  ALTER TABLE demo_requests ADD COLUMN IF NOT EXISTS notified_at TIMESTAMPTZ;
`;

const CORS_HEADERS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Access-Control-Allow-Headers": "Content-Type, Authorization, x-webhook-secret",
};

export async function OPTIONS() {
  return new NextResponse(null, { status: 204, headers: CORS_HEADERS });
}

export async function GET(request: NextRequest) {
  try {
    await pool.query(ENSURE_TABLE_SQL);

    // Use Next.js after() so Vercel keeps the serverless function alive until Resend/Telegram/Slack finishes
    after(async () => {
      try {
        await notifyPendingDemoRequests();
      } catch (err) {
        console.error("[api/demo-requests] notifyPending after() error:", err);
      }
    });

    const { searchParams } = request.nextUrl;
    const q = (searchParams.get("q") || "").trim();
    const status = (searchParams.get("status") || "").trim();
    const businessType = (searchParams.get("businessType") || "").trim();

    const conditions: string[] = [];
    const values: unknown[] = [];

    if (q) {
      values.push(`%${q}%`);
      const idx = values.length;
      conditions.push(
        `(full_name ILIKE $${idx} OR email ILIKE $${idx} OR phone ILIKE $${idx} OR company ILIKE $${idx} OR request_id ILIKE $${idx} OR notes ILIKE $${idx})`
      );
    }

    if (status) {
      values.push(status);
      conditions.push(`status = $${values.length}`);
    }

    if (businessType) {
      values.push(businessType);
      conditions.push(`business_type = $${values.length}`);
    }

    const whereClause = conditions.length > 0 ? `WHERE ${conditions.join(" AND ")}` : "";

    const [rowsRes, summaryRes] = await Promise.all([
      pool.query(
        `
          SELECT
            id,
            request_id,
            full_name,
            phone,
            email,
            company,
            business_type,
            job_title,
            locations,
            notes,
            source,
            status,
            created_at,
            updated_at
          FROM demo_requests
          ${whereClause}
          ORDER BY created_at DESC
          LIMIT 500
        `,
        values
      ),
      pool.query(`
        SELECT
          COUNT(*)::int AS total,
          COUNT(*) FILTER (WHERE status = 'new')::int AS new_count,
          COUNT(*) FILTER (WHERE status = 'contacted')::int AS contacted_count,
          COUNT(*) FILTER (WHERE status = 'demo')::int AS demo_count,
          COUNT(*) FILTER (WHERE status = 'won')::int AS won_count
        FROM demo_requests
      `),
    ]);

    const s = summaryRes.rows[0] || {};

    return NextResponse.json({
      requests: rowsRes.rows,
      summary: {
        total: s.total ?? 0,
        newCount: s.new_count ?? 0,
        contactedCount: s.contacted_count ?? 0,
        demoCount: s.demo_count ?? 0,
        wonCount: s.won_count ?? 0,
      },
    });
  } catch (err) {
    console.error("[api/demo-requests] GET error:", err);
    return NextResponse.json(
      { error: "Không thể tải danh sách yêu cầu Demo" },
      { status: 500 }
    );
  }
}

export async function POST(request: NextRequest) {
  try {
    const webhookSecret = process.env.DEMO_WEBHOOK_SECRET;
    if (webhookSecret) {
      const provided =
        request.headers.get("x-webhook-secret") ||
        request.headers.get("authorization")?.replace(/^Bearer\s+/i, "") ||
        "";
      if (provided !== webhookSecret) {
        return NextResponse.json(
          { error: "Unauthorized webhook secret" },
          { status: 401, headers: CORS_HEADERS }
        );
      }
    }

    await pool.query(ENSURE_TABLE_SQL);
    const body = (await request.json()) as Record<string, unknown>;

    const fullName = String(body.full_name || body.fullName || body.name || "").trim();
    const email = String(body.email || "").trim();
    const company = String(body.company || body.brand || body.business_name || "").trim();
    const phone = String(body.phone || body.tel || "").trim() || null;
    const businessType = String(body.business_type || body.businessType || "").trim() || null;
    const jobTitle = String(body.job_title || body.jobTitle || "").trim() || null;
    const locations = String(body.locations || body.branches || "").trim() || null;
    const notes = String(body.notes || body.message || "").trim() || null;
    const source = String(body.source || "webhook").trim() || "webhook";
    const requestId =
      String(body.request_id || body.requestId || "").trim() ||
      `DEMO-${Date.now()}-${crypto.randomBytes(3).toString("hex").toUpperCase()}`;

    if (!fullName || !email || !company) {
      return NextResponse.json(
        { error: "Thiếu thông tin bắt buộc: full_name, email, company" },
        { status: 400, headers: CORS_HEADERS }
      );
    }

    const inserted = await pool.query(
      `
      INSERT INTO demo_requests (
        request_id, full_name, phone, email, company,
        business_type, job_title, locations, notes, source,
        status, notified_at
      )
      VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, 'new', NOW())
      ON CONFLICT (request_id) DO UPDATE SET
        updated_at = NOW()
      RETURNING *
      `,
      [
        requestId,
        fullName,
        phone,
        email,
        company,
        businessType,
        jobTitle,
        locations,
        notes,
        source,
      ]
    );

    const lead = inserted.rows[0];
    const notifications = await dispatchDemoLeadAlert(lead);

    return NextResponse.json(
      { ok: true, request: lead, notifications },
      { status: 201, headers: CORS_HEADERS }
    );
  } catch (err) {
    console.error("[api/demo-requests] POST error:", err);
    return NextResponse.json(
      { error: "Không thể tạo yêu cầu Demo" },
      { status: 500, headers: CORS_HEADERS }
    );
  }
}
