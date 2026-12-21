import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import { getSessionUser, hashPassword, verifyPassword } from "@/lib/auth";

export async function POST(request: NextRequest) {
  try {
    const user = await getSessionUser();
    if (!user) {
      return NextResponse.json({ error: "Chưa đăng nhập" }, { status: 401 });
    }

    const body = await request.json();
    const currentPassword = String(body.currentPassword || "");
    const newPassword = String(body.newPassword || "");

    if (!currentPassword || newPassword.length < 6) {
      return NextResponse.json(
        { error: "Mật khẩu mới phải có ít nhất 6 ký tự." },
        { status: 400 }
      );
    }

    const res = await pool.query(
      `SELECT password_hash FROM users WHERE id = $1`,
      [user.id]
    );
    if (!res.rows[0] || !verifyPassword(currentPassword, res.rows[0].password_hash)) {
      return NextResponse.json(
        { error: "Mật khẩu hiện tại không đúng." },
        { status: 400 }
      );
    }

    const nextHash = hashPassword(newPassword);
    await pool.query(
      `UPDATE users SET password_hash = $1, updated_at = NOW() WHERE id = $2`,
      [nextHash, user.id]
    );

    return NextResponse.json({ ok: true });
  } catch (err) {
    console.error("POST /api/auth/change-password error:", err);
    return NextResponse.json({ error: "Không thể đổi mật khẩu" }, { status: 500 });
  }
}
