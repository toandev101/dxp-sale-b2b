import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";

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
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
  );
`;

export async function GET(request: NextRequest) {
  try {
    await pool.query(ENSURE_TABLE_SQL);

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
