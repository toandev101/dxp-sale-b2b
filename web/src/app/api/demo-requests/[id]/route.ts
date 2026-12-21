import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";

const VALID_STATUSES = new Set(["new", "contacted", "demo", "proposal", "won", "lost"]);

type RouteContext = { params: Promise<{ id: string }> };

export async function PATCH(request: NextRequest, context: RouteContext) {
  try {
    const { id } = await context.params;
    const numericId = Number(id);
    if (!Number.isInteger(numericId) || numericId <= 0) {
      return NextResponse.json({ error: "ID không hợp lệ" }, { status: 400 });
    }

    const body = (await request.json()) as { status?: string; notes?: string };
    const updates: string[] = [];
    const values: unknown[] = [];

    if (body.status !== undefined) {
      if (!VALID_STATUSES.has(body.status)) {
        return NextResponse.json({ error: "Trạng thái không hợp lệ" }, { status: 400 });
      }
      values.push(body.status);
      updates.push(`status = $${values.length}`);
    }

    if (body.notes !== undefined) {
      values.push(body.notes);
      updates.push(`notes = $${values.length}`);
    }

    if (updates.length === 0) {
      return NextResponse.json({ error: "Không có dữ liệu cần cập nhật" }, { status: 400 });
    }

    updates.push("updated_at = NOW()");
    values.push(numericId);

    const res = await pool.query(
      `
        UPDATE demo_requests
        SET ${updates.join(", ")}
        WHERE id = $${values.length}
        RETURNING *
      `,
      values
    );

    if (res.rowCount === 0) {
      return NextResponse.json({ error: "Không tìm thấy yêu cầu" }, { status: 404 });
    }

    return NextResponse.json({ ok: true, request: res.rows[0] });
  } catch (err) {
    console.error("[api/demo-requests/[id]] PATCH error:", err);
    return NextResponse.json({ error: "Không thể cập nhật yêu cầu" }, { status: 500 });
  }
}

export async function DELETE(_request: NextRequest, context: RouteContext) {
  try {
    const { id } = await context.params;
    const numericId = Number(id);
    if (!Number.isInteger(numericId) || numericId <= 0) {
      return NextResponse.json({ error: "ID không hợp lệ" }, { status: 400 });
    }

    const res = await pool.query(`DELETE FROM demo_requests WHERE id = $1`, [numericId]);
    if (res.rowCount === 0) {
      return NextResponse.json({ error: "Không tìm thấy yêu cầu" }, { status: 404 });
    }

    return NextResponse.json({ ok: true });
  } catch (err) {
    console.error("[api/demo-requests/[id]] DELETE error:", err);
    return NextResponse.json({ error: "Không thể xóa yêu cầu" }, { status: 500 });
  }
}
