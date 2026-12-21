"use client";

import { useCallback, useEffect, useState } from "react";
import { Shield, UserPlus, Users, X } from "lucide-react";

interface UserItem {
  id: number;
  email: string;
  full_name: string | null;
  role: "admin" | "sale";
  is_active: boolean;
  created_at: string;
}

interface AdminUsersModalProps {
  open: boolean;
  onClose: () => void;
}

export function AdminUsersModal({ open, onClose }: AdminUsersModalProps) {
  const [users, setUsers] = useState<UserItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Create form
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<"sale" | "admin">("sale");
  const [creating, setCreating] = useState(false);

  const loadUsers = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetch("/api/users");
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Không thể tải danh sách user");
      setUsers(data.users || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã có lỗi xảy ra");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (open) loadUsers();
  }, [open, loadUsers]);

  if (!open) return null;

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setCreating(true);
    try {
      const res = await fetch("/api/users", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, full_name: fullName, password, role }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.error || "Tạo tài khoản thất bại");
      setEmail("");
      setFullName("");
      setPassword("");
      setRole("sale");
      await loadUsers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lỗi tạo user");
    } finally {
      setCreating(false);
    }
  };

  const handleToggleActive = async (u: UserItem) => {
    setError(null);
    const res = await fetch(`/api/users/${u.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ is_active: !u.is_active }),
    });
    const data = await res.json();
    if (!res.ok) {
      setError(data.error || "Không thể cập nhật trạng thái");
      return;
    }
    await loadUsers();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2">
            <Users className="h-5 w-5 text-emerald-600" />
            <h2 className="text-base font-semibold text-slate-900">
              Quản lý tài khoản Sale B2B (Admin)
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-5 overflow-y-auto px-6 py-5">
          {/* Create new user form */}
          <form
            onSubmit={handleCreate}
            className="rounded-xl border border-emerald-200 bg-emerald-50/40 p-4"
          >
            <div className="mb-3 flex items-center gap-1.5 text-xs font-semibold text-emerald-900">
              <UserPlus className="h-4 w-4 text-emerald-600" />
              Tạo tài khoản Sale B2B mới
            </div>
            <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2">
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="Email (vd: sale2@opero.vn)"
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <input
                type="text"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                placeholder="Họ tên nhân viên"
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <input
                type="password"
                required
                minLength={6}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Mật khẩu tạm (≥ 6 ký tự)"
                className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
              />
              <div className="flex items-center gap-2">
                <select
                  value={role}
                  onChange={(e) => setRole(e.target.value as "sale" | "admin")}
                  className="flex-1 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs focus:border-emerald-500 focus:outline-none"
                >
                  <option value="sale">Role: Sale B2B</option>
                  <option value="admin">Role: Admin</option>
                </select>
                <button
                  type="submit"
                  disabled={creating}
                  className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                >
                  {creating ? "Đang tạo..." : "Tạo user"}
                </button>
              </div>
            </div>
          </form>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-700">
              {error}
            </div>
          )}

          {/* Users list */}
          <div>
            <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
              Danh sách tài khoản ({users.length})
            </h3>
            {loading ? (
              <div className="h-24 animate-pulse rounded-xl bg-slate-100" />
            ) : (
              <div className="divide-y divide-slate-100 rounded-xl border border-slate-200">
                {users.map((u) => (
                  <div
                    key={u.id}
                    className="flex items-center justify-between gap-3 px-4 py-3 text-xs"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-900">{u.email}</span>
                        <span
                          className={`inline-flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            u.role === "admin"
                              ? "bg-slate-900 text-white"
                              : "bg-sky-50 text-sky-700"
                          }`}
                        >
                          {u.role === "admin" && <Shield className="h-2.5 w-2.5" />}
                          {u.role.toUpperCase()}
                        </span>
                        {!u.is_active && (
                          <span className="rounded bg-rose-100 px-1.5 py-0.5 text-[10px] font-semibold text-rose-700">
                            Đã khóa
                          </span>
                        )}
                      </div>
                      {u.full_name && (
                        <p className="mt-0.5 text-slate-500">{u.full_name}</p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => handleToggleActive(u)}
                      className={`rounded-lg border px-2.5 py-1 text-[11px] font-medium ${
                        u.is_active
                          ? "border-rose-200 text-rose-600 hover:bg-rose-50"
                          : "border-emerald-200 text-emerald-700 hover:bg-emerald-50"
                      }`}
                    >
                      {u.is_active ? "Khóa tài khoản" : "Mở khóa"}
                    </button>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
