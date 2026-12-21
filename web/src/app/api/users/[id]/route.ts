import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import { getSessionUser, hashPassword } from "@/lib/auth";

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ id: string }> }
) {
  try {
    const me = await getSessionUser();
    if (!me || me.role !== "admin") {
      return NextResponse.json({ error: "Chỉ Admin mới có quyền cập nhật User." }, { status: 403 });
    }

    const { id } = await context.params;
    const targetId = Number(id);
    if (!Number.isInteger(targetId) || targetId <= 0) {
      return NextResponse.json({ error: "Invalid user ID" }, { status: 400 });
    }

    const body = await request.json();
    const updates: string[] = [];
    const values: unknown[] = [];
    let idx = 1;

    if (typeof body.is_active === "boolean") {
      if (targetId === me.id && !body.is_active) {
        return NextResponse.json({ error: "Không thể tự khóa tài khoản Admin đang dùng." }, { status: 400 });
      }
      updates.push(`is_active = $${idx++}`);
      values.push(body.is_active);
    }

    if (body.role === "admin" || body.role === "sale") {
      if (targetId === me.id && body.role !== "admin") {
        return NextResponse.json({ error: "Không thể tự hạ quyền Admin của chính mình." }, { status: 400 });
      }
      updates.push(`role = $${idx++}`);
      values.push(body.role);
    }

    if (typeof body.newPassword === "string" && body.newPassword.length > 0) {
      if (body.newPassword.length < 6) {
        return NextResponse.json({ error: "Mật khẩu mới phải có ít nhất 6 ký tự." }, { status: 400 });
      }
      updates.push(`password_hash = $${idx++}`);
      values.push(hashPassword(body.newPassword));
    }

    if (updates.length === 0) {
      return NextResponse.json({ error: "Không có trường nào cần cập nhật." }, { status: 400 });
    }

    updates.push("updated_at = NOW()");
    values.push(targetId);

    const res = await pool.query(
      `
      UPDATE users
      SET ${updates.join(", ")}
      WHERE id = $${idx}
      RETURNING id, email, full_name, role, is_active, created_at
      `,
      values
    );

    if (res.rows.length === 0) {
      return NextResponse.json({ error: "Không tìm thấy User" }, { status: 404 });
    }

    return NextResponse.json({ user: res.rows[0] });
  } catch (err) {
    console.error("PATCH /api/users/[id] error:", err);
    return NextResponse.json({ error: "Không thể cập nhật User" }, { status: 500 });
  }
}
