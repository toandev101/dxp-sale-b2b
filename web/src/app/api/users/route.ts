import { NextRequest, NextResponse } from "next/server";
import { pool } from "@/lib/db";
import { getSessionUser, hashPassword } from "@/lib/auth";

export async function GET() {
  const me = await getSessionUser();
  if (!me || me.role !== "admin") {
    return NextResponse.json({ error: "Chỉ Admin mới có quyền xem danh sách User." }, { status: 403 });
  }

  const res = await pool.query(
    `SELECT id, email, full_name, role, is_active, created_at FROM users ORDER BY id ASC`
  );
  return NextResponse.json({ users: res.rows });
}

export async function POST(request: NextRequest) {
  try {
    const me = await getSessionUser();
    if (!me || me.role !== "admin") {
      return NextResponse.json({ error: "Chỉ Admin mới có quyền tạo User." }, { status: 403 });
    }

    const body = await request.json();
    const email = String(body.email || "").trim().toLowerCase();
    const fullName = String(body.full_name || "").trim() || null;
    const password = String(body.password || "");
    const role = body.role === "admin" ? "admin" : "sale";

    if (!email || !email.includes("@")) {
      return NextResponse.json({ error: "Email không hợp lệ." }, { status: 400 });
    }
    if (password.length < 6) {
      return NextResponse.json({ error: "Mật khẩu phải có ít nhất 6 ký tự." }, { status: 400 });
    }

    const passwordHash = hashPassword(password);
    const res = await pool.query(
      `
      INSERT INTO users (email, full_name, password_hash, role)
      VALUES ($1, $2, $3, $4)
      RETURNING id, email, full_name, role, is_active, created_at
      `,
      [email, fullName, passwordHash, role]
    );

    return NextResponse.json({ user: res.rows[0] }, { status: 201 });
  } catch (err: unknown) {
    const pgErr = err as { code?: string };
    if (pgErr?.code === "23505") {
      return NextResponse.json({ error: "Email này đã tồn tại." }, { status: 409 });
    }
    console.error("POST /api/users error:", err);
    return NextResponse.json({ error: "Không thể tạo tài khoản" }, { status: 500 });
  }
}
