"use client";

import { useCallback, useEffect, useState } from "react";
import {
  Briefcase,
  Building2,
  CalendarClock,
  CheckCircle2,
  Download,
  Inbox,
  Mail,
  Phone,
  RefreshCw,
  Search,
  Sparkles,
  Trash2,
} from "lucide-react";
import type { DemoRequestRow, DemoRequestsApiResponse, SalesStatus } from "@/lib/types";

const STATUS_OPTIONS: { value: SalesStatus; label: string; cls: string }[] = [
  { value: "new", label: "Mới", cls: "bg-rose-50 text-rose-700 border-rose-200" },
  { value: "contacted", label: "Đã liên hệ", cls: "bg-sky-50 text-sky-700 border-sky-200" },
  { value: "demo", label: "Hẹn Demo", cls: "bg-violet-50 text-violet-700 border-violet-200" },
  { value: "proposal", label: "Gửi báo giá", cls: "bg-amber-50 text-amber-700 border-amber-200" },
  { value: "won", label: "Đã chốt", cls: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  { value: "lost", label: "Từ chối", cls: "bg-slate-100 text-slate-600 border-slate-200" },
];

const BUSINESS_TYPE_LABELS: Record<string, string> = {
  "single-location": "Cửa hàng đơn lẻ",
  enterprise: "Chuỗi cửa hàng",
  franchises: "Chuỗi nhượng quyền",
  sales: "Tư vấn giải pháp",
  support: "Hỗ trợ khách hàng",
  partnership: "Hợp tác & Đối tác",
};

const JOB_TITLE_LABELS: Record<string, string> = {
  "owner-ceo": "Chủ quán / Founder / CEO",
  operations: "Giám đốc vận hành (COO / Ops)",
  marketing: "Giám đốc Marketing / Tăng trưởng",
  "it-digital": "Công nghệ / Chuyển đổi số (IT)",
  "store-manager": "Quản lý cửa hàng / Khu vực",
  franchise: "Quản lý nhượng quyền / Chuỗi",
  other: "Khác",
};

const SOURCE_LABELS: Record<string, string> = {
  home_olo_embedded_form: "Form Trang chủ",
  "header-cta": "Nút Header Demo",
  "contact-page:sales": "Trang Liên hệ · Tư vấn",
  "contact-page:support": "Trang Liên hệ · Hỗ trợ",
  "contact-page:partnership": "Trang Liên hệ · Hợp tác",
  platform_zone_routing: "Trang Zone Routing",
  platform_ordering_4_channels: "Trang 4 Kênh đặt hàng",
};

function formatDateTime(iso: string): string {
  try {
    return new Date(iso).toLocaleString("vi-VN", {
      day: "2-digit",
      month: "2-digit",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return iso;
  }
}

interface DemoRequestsPanelProps {
  onNewCountChange?: (count: number) => void;
}

export function DemoRequestsPanel({ onNewCountChange }: DemoRequestsPanelProps) {
  const [data, setData] = useState<DemoRequestsApiResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [businessTypeFilter, setBusinessTypeFilter] = useState("");
  const [expandedId, setExpandedId] = useState<number | null>(null);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedSearch(search), 250);
    return () => clearTimeout(t);
  }, [search]);

  const fetchRequests = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      if (debouncedSearch) params.set("q", debouncedSearch);
      if (statusFilter) params.set("status", statusFilter);
      if (businessTypeFilter) params.set("businessType", businessTypeFilter);

      const res = await fetch(`/api/demo-requests?${params.toString()}`);
      const json = (await res.json()) as DemoRequestsApiResponse & { error?: string };
      if (!res.ok) throw new Error(json.error || "Không thể tải dữ liệu");
      setData(json);
      onNewCountChange?.(json.summary.newCount);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã có lỗi xảy ra");
    } finally {
      setLoading(false);
    }
  }, [debouncedSearch, statusFilter, businessTypeFilter, onNewCountChange]);

  useEffect(() => {
    fetchRequests();
  }, [fetchRequests]);

  const handleStatusChange = async (id: number, nextStatus: SalesStatus) => {
    try {
      const res = await fetch(`/api/demo-requests/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ status: nextStatus }),
      });
      if (res.ok) {
        await fetchRequests();
      }
    } catch {
      // ignore transient error
    }
  };

  const handleDelete = async (row: DemoRequestRow) => {
    if (!window.confirm(`Xóa yêu cầu ${row.request_id} (${row.full_name} — ${row.company})?`)) {
      return;
    }
    try {
      const res = await fetch(`/api/demo-requests/${row.id}`, { method: "DELETE" });
      if (res.ok) {
        await fetchRequests();
      }
    } catch {
      // ignore transient error
    }
  };

  const handleExportCsv = () => {
    const rows = data?.requests ?? [];
    if (rows.length === 0) return;

    const headers = [
      "Mã yêu cầu",
      "Ngày gửi",
      "Họ và tên",
      "Số điện thoại",
      "Email",
      "Thương hiệu / Công ty",
      "Mô hình kinh doanh",
      "Chức danh",
      "Nguồn",
      "Trạng thái",
      "Ghi chú",
    ];
    const escape = (v: string | null | undefined) =>
      `"${String(v ?? "").replaceAll('"', '""')}"`;

    const csvLines = [
      headers.map(escape).join(","),
      ...rows.map((r) =>
        [
          r.request_id,
          formatDateTime(r.created_at),
          r.full_name,
          r.phone || "",
          r.email,
          r.company,
          BUSINESS_TYPE_LABELS[r.business_type || ""] || r.business_type || "",
          JOB_TITLE_LABELS[r.job_title || ""] || r.job_title || "",
          SOURCE_LABELS[r.source || ""] || r.source || "",
          STATUS_OPTIONS.find((s) => s.value === r.status)?.label || r.status,
          r.notes || "",
        ]
          .map(escape)
          .join(",")
      ),
    ];

    const blob = new Blob(["\uFEFF" + csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `opero-demo-requests-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const summary = data?.summary;
  const requests = data?.requests ?? [];

  return (
    <div className="space-y-5">
      {/* KPI Cards */}
      <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Tổng yêu cầu từ Website</span>
            <Inbox className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-3xl font-bold tabular-nums text-slate-900">
            {summary ? summary.total.toLocaleString("vi-VN") : "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Mới (Chờ liên hệ)</span>
            <Sparkles className="h-4 w-4 text-rose-600" />
          </div>
          <p className="mt-2 text-3xl font-bold tabular-nums text-rose-600">
            {summary ? summary.newCount.toLocaleString("vi-VN") : "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Đã liên hệ / Hẹn Demo</span>
            <CalendarClock className="h-4 w-4 text-sky-600" />
          </div>
          <p className="mt-2 text-3xl font-bold tabular-nums text-slate-900">
            {summary
              ? (summary.contactedCount + summary.demoCount).toLocaleString("vi-VN")
              : "—"}
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between text-xs font-medium text-slate-500">
            <span>Đã chốt hợp đồng</span>
            <CheckCircle2 className="h-4 w-4 text-emerald-600" />
          </div>
          <p className="mt-2 text-3xl font-bold tabular-nums text-emerald-600">
            {summary ? summary.wonCount.toLocaleString("vi-VN") : "—"}
          </p>
        </div>
      </section>

      {/* Filters & Actions */}
      <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center gap-3">
          <div className="relative min-w-[240px] flex-1">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm theo tên, SĐT, email, thương hiệu, mã yêu cầu..."
              className="h-10 w-full rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 text-sm text-slate-900 outline-none focus:border-emerald-500 focus:bg-white"
            />
          </div>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="h-10 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 outline-none focus:border-emerald-500"
          >
            <option value="">Tất cả trạng thái</option>
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>

          <select
            value={businessTypeFilter}
            onChange={(e) => setBusinessTypeFilter(e.target.value)}
            className="h-10 rounded-lg border border-slate-200 bg-white px-3 text-sm text-slate-700 outline-none focus:border-emerald-500"
          >
            <option value="">Tất cả mô hình</option>
            <option value="single-location">Cửa hàng đơn lẻ</option>
            <option value="enterprise">Chuỗi cửa hàng</option>
            <option value="franchises">Chuỗi nhượng quyền</option>
            <option value="sales">Liên hệ · Tư vấn</option>
            <option value="support">Liên hệ · Hỗ trợ</option>
            <option value="partnership">Liên hệ · Hợp tác</option>
          </select>

          <button
            type="button"
            onClick={fetchRequests}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 text-sm font-medium text-slate-700 hover:bg-slate-50 cursor-pointer"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Làm mới
          </button>

          <button
            type="button"
            onClick={handleExportCsv}
            disabled={requests.length === 0}
            className="inline-flex h-10 items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 text-sm font-semibold text-white hover:bg-emerald-700 disabled:opacity-50 cursor-pointer"
          >
            <Download className="h-4 w-4" />
            Xuất CSV
          </button>
        </div>
      </section>

      {/* Error State */}
      {error && (
        <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
          {error}
        </div>
      )}

      {/* Table */}
      <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full min-w-[960px] border-collapse text-left text-sm">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="px-4 py-3.5">Mã / Thời gian</th>
                <th className="px-4 py-3.5">Khách hàng</th>
                <th className="px-4 py-3.5">Thương hiệu &amp; Vai trò</th>
                <th className="px-4 py-3.5">Nguồn &amp; Nội dung</th>
                <th className="px-4 py-3.5">Trạng thái</th>
                <th className="px-4 py-3.5 text-right">Xóa</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {loading && requests.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-slate-400">
                    Đang tải danh sách yêu cầu Demo...
                  </td>
                </tr>
              ) : requests.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-12 text-center text-slate-400">
                    Chưa có yêu cầu Demo / Liên hệ nào khớp bộ lọc.
                  </td>
                </tr>
              ) : (
                requests.map((row) => {
                  const statusMeta =
                    STATUS_OPTIONS.find((s) => s.value === row.status) ?? STATUS_OPTIONS[0];
                  const isExpanded = expandedId === row.id;
                  return (
                    <tr
                      key={row.id}
                      onClick={() => setExpandedId(isExpanded ? null : row.id)}
                      className="cursor-pointer transition-colors hover:bg-slate-50/80"
                    >
                      <td className="px-4 py-3.5 align-top">
                        <p className="font-mono text-xs font-bold text-slate-900">
                          {row.request_id}
                        </p>
                        <p className="mt-1 text-xs text-slate-500 tabular-nums">
                          {formatDateTime(row.created_at)}
                        </p>
                      </td>

                      <td className="px-4 py-3.5 align-top">
                        <p className="font-semibold text-slate-900">{row.full_name}</p>
                        {row.phone && (
                          <a
                            href={`tel:${row.phone.replace(/\s+/g, "")}`}
                            onClick={(e) => e.stopPropagation()}
                            className="mt-1 inline-flex items-center gap-1 text-xs font-medium text-emerald-700 hover:underline tabular-nums"
                          >
                            <Phone className="h-3 w-3" />
                            {row.phone}
                          </a>
                        )}
                        <div>
                          <a
                            href={`mailto:${row.email}`}
                            onClick={(e) => e.stopPropagation()}
                            className="mt-0.5 inline-flex items-center gap-1 text-xs text-slate-600 hover:text-emerald-700 hover:underline"
                          >
                            <Mail className="h-3 w-3" />
                            {row.email}
                          </a>
                        </div>
                      </td>

                      <td className="px-4 py-3.5 align-top">
                        <p className="inline-flex items-center gap-1.5 font-semibold text-slate-900">
                          <Building2 className="h-3.5 w-3.5 text-slate-400" />
                          {row.company}
                        </p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {row.business_type && (
                            <span className="inline-flex rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700 ring-1 ring-emerald-200">
                              {BUSINESS_TYPE_LABELS[row.business_type] || row.business_type}
                            </span>
                          )}
                          {row.job_title && (
                            <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700">
                              <Briefcase className="h-2.5 w-2.5" />
                              {JOB_TITLE_LABELS[row.job_title] || row.job_title}
                            </span>
                          )}
                        </div>
                      </td>

                      <td className="max-w-[300px] px-4 py-3.5 align-top">
                        {row.source && (
                          <span className="inline-flex rounded bg-slate-100 px-1.5 py-0.5 font-mono text-[10.5px] font-medium text-slate-600">
                            {SOURCE_LABELS[row.source] || row.source}
                          </span>
                        )}
                        <p
                          className={`mt-1 text-xs leading-relaxed text-slate-600 ${
                            isExpanded ? "whitespace-pre-wrap" : "line-clamp-2"
                          }`}
                        >
                          {row.notes || "—"}
                        </p>
                      </td>

                      <td
                        className="px-4 py-3.5 align-top"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <select
                          value={row.status}
                          onChange={(e) =>
                            handleStatusChange(row.id, e.target.value as SalesStatus)
                          }
                          className={`rounded-lg border px-2.5 py-1.5 text-xs font-semibold outline-none cursor-pointer ${statusMeta.cls}`}
                        >
                          {STATUS_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </td>

                      <td
                        className="px-4 py-3.5 align-top text-right"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <button
                          type="button"
                          onClick={() => handleDelete(row)}
                          title="Xóa yêu cầu"
                          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-slate-400 hover:bg-rose-50 hover:text-rose-600 cursor-pointer"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}
