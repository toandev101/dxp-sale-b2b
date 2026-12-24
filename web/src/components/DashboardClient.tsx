"use client";

import { useCallback, useEffect, useState } from "react";
import {
  ArrowUpDown,
  Ban,
  BarChart3,
  Bell,
  Building2,
  Calendar,
  Check,
  ChevronRight,
  Copy,
  Download,
  ExternalLink,
  Flame,
  Inbox,
  KeyRound,
  LogOut,
  Mail,
  MapPin,
  MessageCircle,
  Phone,
  RefreshCw,
  Search,
  Store,
  Target,
  Upload,
  Users,
} from "lucide-react";
import type { BrandRow, BrandsApiResponse, ChainConfidence, OrderingStatus, SalesStatus } from "@/lib/types";
import { AdminUsersModal } from "./AdminUsersModal";
import { BrandDetailDrawer } from "./BrandDetailDrawer";
import { ChangePasswordModal } from "./ChangePasswordModal";
import { DemoRequestsPanel } from "./DemoRequestsPanel";
import { ImportModal } from "./ImportModal";
import { MarketCharts } from "./MarketCharts";
import { NotificationSettingsModal } from "./NotificationSettingsModal";

type SortField = "branch_count" | "lead_score" | "avg_rating" | "total_votes" | "display_name";

const ORDERING_BADGE: Record<OrderingStatus, { label: string; cls: string }> = {
  facebook_only: {
    label: "Chỉ có FB/MXH",
    cls: "bg-amber-50 text-amber-700 ring-amber-200",
  },
  none: {
    label: "Chưa có Web",
    cls: "bg-rose-50 text-rose-700 ring-rose-200",
  },
  static_web: {
    label: "Web tĩnh",
    cls: "bg-sky-50 text-sky-700 ring-sky-200",
  },
  has_ordering: {
    label: "Đã có Ordering",
    cls: "bg-slate-100 text-slate-600 ring-slate-200",
  },
  unknown: {
    label: "Chưa rõ",
    cls: "bg-slate-50 text-slate-500 ring-slate-200",
  },
};

const TIER_BADGE: Record<string, { label: string; cls: string }> = {
  A: { label: "Tier A", cls: "bg-emerald-600 text-white" },
  B: { label: "Tier B", cls: "bg-sky-600 text-white" },
  C: { label: "Tier C", cls: "bg-violet-600 text-white" },
  S2: { label: "2 CN", cls: "bg-amber-100 text-amber-800" },
  S1: { label: "1 CN", cls: "bg-slate-200 text-slate-700" },
};

const CONFIDENCE_BADGE: Record<ChainConfidence, { label: string; cls: string }> = {
  verified: { label: "✓ Chuỗi thật", cls: "bg-emerald-600 text-white" },
  high: { label: "Tin cậy cao", cls: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200" },
  medium: { label: "Trung bình", cls: "bg-slate-100 text-slate-600" },
  low: { label: "Nghi trùng tên", cls: "bg-amber-50 text-amber-700 ring-1 ring-amber-200" },
  not_a_chain: { label: "Đã loại", cls: "bg-rose-50 text-rose-700 ring-1 ring-rose-200" },
};

const SALES_STATUS_LABELS: { value: SalesStatus; label: string }[] = [
  { value: "new", label: "Mới" },
  { value: "contacted", label: "Đã liên hệ" },
  { value: "demo", label: "Hẹn Demo" },
  { value: "proposal", label: "Proposal" },
  { value: "won", label: "Đã chốt" },
  { value: "lost", label: "Từ chối" },
];

export function DashboardClient() {
  const [activeTab, setActiveTab] = useState<"brands" | "demo-requests">("brands");
  const [demoNewCount, setDemoNewCount] = useState<number>(0);
  const [data, setData] = useState<BrandsApiResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [showCharts, setShowCharts] = useState(true);

  // Filters — default minBranches = 3 (Tier A+) & focus on TP.HCM & Ha Noi
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [minBranches, setMinBranches] = useState<number>(3);
  const [city, setCity] = useState("KEY_HUBS");
  const [cuisine, setCuisine] = useState("");
  const [tier, setTier] = useState("");
  const [salesStatus, setSalesStatus] = useState("");
  const [confidence, setConfidence] = useState("active");
  const [assignedTo, setAssignedTo] = useState("");
  const [followUp, setFollowUp] = useState("");
  const [deliveryApp, setDeliveryApp] = useState("");
  const [sortBy, setSortBy] = useState<SortField>("lead_score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");

  // Modals / Drawers
  const [selectedBrandId, setSelectedBrandId] = useState<number | null>(null);
  const [copiedBrandId, setCopiedBrandId] = useState<number | null>(null);
  const [importOpen, setImportOpen] = useState(false);
  const [changePwOpen, setChangePwOpen] = useState(false);
  const [adminUsersOpen, setAdminUsersOpen] = useState(false);
  const [notifySettingsOpen, setNotifySettingsOpen] = useState(false);
  const [currentUser, setCurrentUser] = useState<{
    email: string;
    full_name: string | null;
    role: "admin" | "sale";
  } | null>(null);

  useEffect(() => {
    fetch("/api/auth/me")
      .then((res) => (res.ok ? res.json() : null))
      .then((d) => {
        if (d?.user) setCurrentUser(d.user);
      })
      .catch(() => {});

    fetch("/api/demo-requests")
      .then((res) => (res.ok ? res.json() : null))
      .then((d) => {
        if (typeof d?.summary?.newCount === "number") {
          setDemoNewCount(d.summary.newCount);
        }
      })
      .catch(() => {});
  }, []);

  const handleLogout = async () => {
    await fetch("/api/auth/logout", { method: "POST" });
    window.location.href = "/login";
  };

  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const fetchBrands = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams({
        minBranches: String(minBranches),
        sortBy,
        sortDir,
      });
      if (debouncedSearch) params.set("q", debouncedSearch);
      if (city) params.set("city", city);
      if (cuisine) params.set("cuisine", cuisine);
      if (tier) params.set("tier", tier);
      if (salesStatus) params.set("salesStatus", salesStatus);
      if (confidence) params.set("confidence", confidence);
      if (assignedTo) params.set("assignedTo", assignedTo);
      if (followUp) params.set("followUp", followUp);
      if (deliveryApp) params.set("deliveryApp", deliveryApp);

      const res = await fetch(`/api/brands?${params.toString()}`);
      const json = await res.json();
      if (!res.ok) {
        throw new Error(json.error || "Không thể tải dữ liệu");
      }
      setData(json);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã có lỗi xảy ra");
    } finally {
      setLoading(false);
    }
  }, [minBranches, sortBy, sortDir, debouncedSearch, city, cuisine, tier, salesStatus, confidence, assignedTo, followUp, deliveryApp]);

  useEffect(() => {
    fetchBrands();
  }, [fetchBrands]);

  const toggleSort = (field: SortField) => {
    if (sortBy === field) {
      setSortDir((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(field);
      setSortDir(field === "display_name" ? "asc" : "desc");
    }
  };

  const handleQuickSalesStatus = async (
    e: React.ChangeEvent<HTMLSelectElement>,
    brandId: number
  ) => {
    e.stopPropagation();
    const nextStatus = e.target.value as SalesStatus;
    try {
      const res = await fetch(`/api/brands/${brandId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sales_status: nextStatus }),
      });
      if (res.ok) {
        setData((prev) =>
          prev
            ? {
                ...prev,
                brands: prev.brands.map((b) =>
                  b.id === brandId ? { ...b, sales_status: nextStatus } : b
                ),
              }
            : prev
        );
      }
    } catch {
      // Ignore transient UI error; user can retry
    }
  };

  const handleQuickConfidence = async (
    e: React.MouseEvent,
    brandId: number,
    nextConfidence: ChainConfidence
  ) => {
    e.stopPropagation();
    try {
      const res = await fetch(`/api/brands/${brandId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ chain_confidence: nextConfidence }),
      });
      if (res.ok) {
        setData((prev) => {
          if (!prev) return prev;
          const updated =
            nextConfidence === "not_a_chain" && confidence !== "not_a_chain" && confidence !== "all"
              ? prev.brands.filter((b) => b.id !== brandId)
              : prev.brands.map((b) =>
                  b.id === brandId ? { ...b, chain_confidence: nextConfidence } : b
                );
          return { ...prev, brands: updated };
        });
      }
    } catch {
      // Ignore transient UI error
    }
  };

  const handleQuickAssign = async (
    e: React.ChangeEvent<HTMLSelectElement>,
    brandId: number
  ) => {
    e.stopPropagation();
    const raw = e.target.value;
    const nextUserId = raw ? Number(raw) : null;
    try {
      const res = await fetch(`/api/brands/${brandId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ assigned_to_user_id: nextUserId }),
      });
      if (res.ok) {
        const rep = (data?.filters.salesReps ?? []).find((r) => r.id === nextUserId);
        setData((prev) =>
          prev
            ? {
                ...prev,
                brands: prev.brands.map((b) =>
                  b.id === brandId
                    ? {
                        ...b,
                        assigned_to_user_id: nextUserId,
                        assigned_to_name: rep?.full_name ?? null,
                        assigned_to_email: rep?.email ?? null,
                      }
                    : b
                ),
              }
            : prev
        );
      }
    } catch {
      // Ignore transient UI error
    }
  };

  const handleQuickFollowUp = async (
    e: React.ChangeEvent<HTMLInputElement>,
    brandId: number
  ) => {
    e.stopPropagation();
    const nextDate = e.target.value || null;
    try {
      const res = await fetch(`/api/brands/${brandId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ next_follow_up_at: nextDate }),
      });
      if (res.ok) {
        setData((prev) =>
          prev
            ? {
                ...prev,
                brands: prev.brands.map((b) =>
                  b.id === brandId ? { ...b, next_follow_up_at: nextDate } : b
                ),
              }
            : prev
        );
      }
    } catch {
      // Ignore transient UI error
    }
  };

  const handleExportCsv = () => {
    const params = new URLSearchParams({
      minBranches: String(minBranches),
      confidence,
    });
    if (city) params.set("city", city);
    if (cuisine) params.set("cuisine", cuisine);
    if (tier) params.set("tier", tier);
    if (salesStatus) params.set("salesStatus", salesStatus);
    if (assignedTo) params.set("assignedTo", assignedTo);
    if (followUp) params.set("followUp", followUp);
    if (deliveryApp) params.set("deliveryApp", deliveryApp);
    window.location.href = `/api/export?${params.toString()}`;
  };

  const todayIso = new Date().toISOString().slice(0, 10);

  const normalizePhoneDigits = (raw: string | null) => {
    if (!raw) return "";
    const digits = raw.replace(/\D/g, "");
    if (digits.startsWith("84") && digits.length >= 11) {
      return "0" + digits.slice(2);
    }
    return digits;
  };

  const buildZaloPitch = (brand: BrandRow) => {
    const senderName =
      currentUser?.full_name?.trim() ||
      (currentUser?.email ? currentUser.email.split("@")[0] : "team Opero");
    const cityLabel = brand.cities[0] || "Việt Nam";
    const appsList = [
      brand.on_grabfood ? "GrabFood" : null,
      brand.on_shopeefood ? "ShopeeFood" : null,
    ].filter(Boolean);
    const appText =
      appsList.length > 0 ? appsList.join(" & ") : "GrabFood/ShopeeFood";

    if (brand.ordering_status === "static_web") {
      return `Chào anh/chị bên ${brand.display_name}, em là ${senderName} từ Opero (opero.vn). Em thấy ${brand.display_name} (${brand.branch_count} chi nhánh tại ${cityLabel}) đang bán trên ${appText}, còn website hiện tại chưa có luồng đặt món online đồng bộ về từng chi nhánh. Bên em chuyên triển khai Web/Zalo Mini App đặt món riêng giúp chuỗi tăng đơn trực tiếp và giảm phụ thuộc phí sàn 25-30%. Em gửi anh/chị xem thử demo 3 phút nhé!`;
    }
    if (brand.ordering_status === "has_ordering") {
      const stackText = brand.tech_stack ? ` (${brand.tech_stack})` : "";
      return `Chào anh/chị bên ${brand.display_name}, em là ${senderName} từ Opero (opero.vn). Em thấy chuỗi mình (${brand.branch_count} chi nhánh tại ${cityLabel}) đã bán trên ${appText} và có kênh đặt món online${stackText}. Bên em có giải pháp tối ưu tỷ lệ chuyển đổi kết hợp Zalo Mini App & Loyalty đa chi nhánh cho chuỗi F&B. Nếu bên mình muốn tăng đơn trực tiếp và giữ chân khách cũ tốt hơn, anh/chị cho em gửi tài liệu tham khảo nhé!`;
    }
    return `Chào anh/chị bên ${brand.display_name}, em là ${senderName} từ Opero (opero.vn). Em thấy ${brand.display_name} hiện đã có ${brand.branch_count} chi nhánh tại ${cityLabel} và đang bán trên ${appText} (mất 25-30% chiết khấu sàn). Bên em có giải pháp Web/Zalo Mini App đặt món riêng giúp chuỗi chuyển khách quen về kênh riêng, giữ trọn data khách và tiết kiệm chi phí sàn. Anh/chị cho em xin 10 phút gửi demo mẫu riêng cho ${brand.display_name} nhé!`;
  };

  const handleCopyZaloPitch = async (
    e: React.MouseEvent,
    brand: BrandRow
  ) => {
    e.stopPropagation();
    const text = buildZaloPitch(brand);
    try {
      await navigator.clipboard.writeText(text);
      setCopiedBrandId(brand.id);
      setTimeout(() => {
        setCopiedBrandId((prev) => (prev === brand.id ? null : prev));
      }, 2000);
    } catch {
      // Fallback for older browsers
      window.prompt("Copy mẫu tin nhắn Zalo:", text);
    }
  };

  const summary = data?.summary;
  const brands: BrandRow[] = data?.brands ?? [];

  return (
    <div className="min-h-screen bg-slate-50">
      {/* Header */}
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-5 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-emerald-600 text-white shadow-sm">
              <Store className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-xl font-bold tracking-tight text-slate-900">
                  Opero Ordering — Bản đồ Thị trường F&amp;B Việt Nam
                </h1>
                <span className="hidden rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200 sm:inline">
                  opero.vn B2B
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Tổng hợp chuỗi nhà hàng (GrabFood • OpenStreetMap • Google Places) &amp; chấm điểm Lead B2B
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {currentUser && (
              <div className="flex items-center gap-1.5 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs">
                <span className="font-medium text-slate-700">{currentUser.email}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                    currentUser.role === "admin"
                      ? "bg-slate-900 text-white"
                      : "bg-sky-100 text-sky-800"
                  }`}
                >
                  {currentUser.role}
                </span>
              </div>
            )}
            {currentUser?.role === "admin" && (
              <>
                <button
                  type="button"
                  onClick={() => setNotifySettingsOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                  title="Cài đặt cảnh báo Telegram / Slack / Email"
                >
                  <Bell className="h-3.5 w-3.5 text-amber-600" />
                  Cảnh báo
                </button>
                <button
                  type="button"
                  onClick={() => setAdminUsersOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-xs font-semibold text-slate-800 hover:bg-slate-50"
                >
                  <Users className="h-3.5 w-3.5 text-emerald-600" />
                  Quản lý User
                </button>
              </>
            )}
            <button
              type="button"
              onClick={() => setChangePwOpen(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              title="Đổi mật khẩu"
            >
              <KeyRound className="h-3.5 w-3.5" />
              Đổi MK
            </button>
            <button
              type="button"
              onClick={handleLogout}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
              title="Đăng xuất"
            >
              <LogOut className="h-3.5 w-3.5" />
            </button>
            {activeTab === "brands" && (
              <>
                <button
                  type="button"
                  onClick={() => setShowCharts((v) => !v)}
                  className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-2 text-sm font-medium ${
                    showCharts
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                      : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                  }`}
                >
                  <BarChart3 className="h-4 w-4" />
                  Biểu đồ
                </button>
                <button
                  type="button"
                  onClick={fetchBrands}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
                  Làm mới
                </button>
                <button
                  type="button"
                  onClick={() => setImportOpen(true)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-emerald-200 bg-emerald-50 px-3.5 py-2 text-sm font-medium text-emerald-700 hover:bg-emerald-100"
                >
                  <Upload className="h-4 w-4" />
                  Import JSON
                </button>
                <button
                  type="button"
                  onClick={handleExportCsv}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-2 text-sm font-semibold text-white shadow-sm hover:bg-emerald-700"
                >
                  <Download className="h-4 w-4" />
                  Xuất CSV Sales
                </button>
              </>
            )}
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="mx-auto max-w-7xl px-4 sm:px-6 lg:px-8">
          <nav className="-mb-px flex items-center gap-6" aria-label="Dashboard tabs">
            <button
              type="button"
              onClick={() => setActiveTab("brands")}
              className={`inline-flex items-center gap-2 border-b-2 py-3 text-sm font-semibold transition-colors cursor-pointer ${
                activeTab === "brands"
                  ? "border-emerald-600 text-emerald-700"
                  : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
              }`}
            >
              <Building2 className="h-4 w-4" />
              <span>Bản đồ Chuỗi F&amp;B</span>
            </button>

            <button
              type="button"
              onClick={() => setActiveTab("demo-requests")}
              className={`inline-flex items-center gap-2 border-b-2 py-3 text-sm font-semibold transition-colors cursor-pointer ${
                activeTab === "demo-requests"
                  ? "border-emerald-600 text-emerald-700"
                  : "border-transparent text-slate-500 hover:border-slate-300 hover:text-slate-700"
              }`}
            >
              <Inbox className="h-4 w-4" />
              <span>Yêu cầu Demo &amp; Liên hệ</span>
              {demoNewCount > 0 && (
                <span className="rounded-full bg-rose-600 px-2 py-0.5 text-[11px] font-bold text-white tabular-nums">
                  {demoNewCount}
                </span>
              )}
            </button>
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6 lg:px-8">
        {activeTab === "demo-requests" ? (
          <DemoRequestsPanel onNewCountChange={setDemoNewCount} />
        ) : (
          <>
        {/* KPI Cards */}
        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Thương hiệu (≥ {minBranches} chi nhánh)</span>
              <Building2 className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tabular-nums text-slate-900">
                {summary ? summary.qualifyingBrands : "—"}
              </span>
              {summary && (
                <span className="text-xs text-slate-400">
                  / {summary.totalBrands.toLocaleString("vi-VN")} chuỗi
                </span>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Tổng số cửa hàng / chi nhánh</span>
              <Store className="h-4 w-4 text-sky-600" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tabular-nums text-slate-900">
                {summary ? summary.qualifyingBranches.toLocaleString("vi-VN") : "—"}
              </span>
              {summary && (
                <span className="text-xs text-slate-400">
                  / {summary.totalBranches.toLocaleString("vi-VN")} điểm bán
                </span>
              )}
            </div>
          </div>

          <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5 shadow-xs">
            <div className="flex items-center justify-between text-xs font-medium text-emerald-800">
              <span>Nhóm Vàng — Tier A (3–15 CN)</span>
              <Target className="h-4 w-4 text-emerald-600" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tabular-nums text-emerald-900">
                {summary ? summary.tierACount : "—"}
              </span>
              <span className="text-xs text-emerald-700">ưu tiên chào Opero</span>
            </div>
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
            <div className="flex items-center justify-between text-xs font-medium text-slate-500">
              <span>Lead Score trung bình</span>
              <Flame className="h-4 w-4 text-amber-500" />
            </div>
            <div className="mt-2 flex items-baseline gap-2">
              <span className="text-3xl font-bold tabular-nums text-slate-900">
                {summary?.avgLeadScore ? summary.avgLeadScore.toFixed(0) : "—"}
              </span>
              <span className="text-xs text-slate-400">
                / 100 · {summary?.totalCities ?? 0} tỉnh/TP
              </span>
            </div>
          </div>
        </section>

        {/* Market Overview Charts */}
        {showCharts && data?.charts && (
          <MarketCharts
            charts={data.charts}
            onSelectCity={(c) => setCity((prev) => (prev === c ? "" : c))}
            onSelectTier={(t) => {
              setTier((prev) => (prev === t ? "" : t));
              if (t === "S1" || t === "S2") setMinBranches(1);
            }}
            onSelectCuisine={(cu) => setCuisine((prev) => (prev === cu ? "" : cu))}
          />
        )}

        {/* Mini KPI đội Sale */}
        {data?.salesKpi && data.salesKpi.length > 0 && (
          <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-slate-600">
                <Users className="h-4 w-4 text-emerald-600" />
                <span>KPI Đội Sale (Click vào từng Sale để lọc Lead)</span>
              </div>
              <span className="text-[11px] text-slate-400">
                Theo dõi tiến độ gọi &amp; lịch hẹn thực tế
              </span>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {data.salesKpi.map((rep) => {
                const isSelected = assignedTo === String(rep.userId);
                return (
                  <button
                    key={rep.userId}
                    type="button"
                    onClick={() =>
                      setAssignedTo((prev) =>
                        prev === String(rep.userId) ? "" : String(rep.userId)
                      )
                    }
                    className={`flex flex-col gap-2 rounded-xl border p-3 text-left transition ${
                      isSelected
                        ? "border-sky-500 bg-sky-50/70 ring-1 ring-sky-200"
                        : "border-slate-200 bg-slate-50/60 hover:border-slate-300 hover:bg-white"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div className="min-w-0">
                        <div className="truncate text-sm font-semibold text-slate-900">
                          {rep.name}
                        </div>
                        <div className="truncate text-[11px] text-slate-500">
                          {rep.email}
                        </div>
                      </div>
                      {rep.dueToday > 0 && (
                        <span className="shrink-0 rounded-full bg-rose-100 px-2 py-0.5 text-[11px] font-bold text-rose-700">
                          {rep.dueToday} cần gọi
                        </span>
                      )}
                    </div>
                    <div className="grid grid-cols-4 gap-1.5 text-center text-[11px]">
                      <div className="rounded-lg bg-white px-1.5 py-1 ring-1 ring-slate-200/70">
                        <div className="font-bold text-slate-900">{rep.assigned}</div>
                        <div className="text-[10px] text-slate-400">Được giao</div>
                      </div>
                      <div className="rounded-lg bg-white px-1.5 py-1 ring-1 ring-slate-200/70">
                        <div className="font-bold text-sky-700">{rep.contacted}</div>
                        <div className="text-[10px] text-slate-400">Đã gọi</div>
                      </div>
                      <div className="rounded-lg bg-white px-1.5 py-1 ring-1 ring-slate-200/70">
                        <div className="font-bold text-amber-600">{rep.demo}</div>
                        <div className="text-[10px] text-slate-400">Hẹn Demo</div>
                      </div>
                      <div className="rounded-lg bg-white px-1.5 py-1 ring-1 ring-slate-200/70">
                        <div className="font-bold text-emerald-700">{rep.won}</div>
                        <div className="text-[10px] text-slate-400">Đã chốt</div>
                      </div>
                    </div>
                  </button>
                );
              })}
            </div>
          </section>
        )}

        {/* Filter Bar */}
        <section className="rounded-2xl border border-slate-200 bg-white p-4 shadow-xs">
          <div className="flex flex-col gap-3">
            <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
              <div className="relative flex-1">
                <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
                <input
                  type="text"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  placeholder="Tìm thương hiệu, SĐT, website, khu vực (VD: ToCoToCo, Highlands, Đà Nẵng...)"
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 py-2.5 pl-9 pr-4 text-sm text-slate-900 placeholder:text-slate-400 focus:border-emerald-500 focus:bg-white focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
                />
              </div>

              <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1 text-xs font-medium">
                {[
                  { label: "≥ 3 CN (Tier A+)", value: 3, tierReset: "" },
                  { label: "≥ 4 CN", value: 4, tierReset: "" },
                  { label: "2 CN", value: 1, tierReset: "S2" },
                  { label: "1 CN", value: 1, tierReset: "S1" },
                  { label: "Tất cả", value: 1, tierReset: "" },
                ].map((opt) => {
                  const active =
                    opt.tierReset !== ""
                      ? tier === opt.tierReset
                      : tier === "" && minBranches === opt.value;
                  return (
                    <button
                      key={opt.label}
                      type="button"
                      onClick={() => {
                        setMinBranches(opt.value);
                        setTier(opt.tierReset);
                      }}
                      className={`rounded-lg px-2.5 py-1.5 transition ${
                        active
                          ? "bg-emerald-600 text-white shadow-xs"
                          : "text-slate-600 hover:text-slate-900"
                      }`}
                    >
                      {opt.label}
                    </button>
                  );
                })}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                value={confidence}
                onChange={(e) => setConfidence(e.target.value)}
                className="rounded-xl border border-emerald-200 bg-emerald-50/50 px-3 py-1.5 text-xs font-semibold text-emerald-800 focus:border-emerald-500 focus:outline-none"
              >
                <option value="active">Ẩn quán nghi trùng tên (Mặc định)</option>
                <option value="high_only">Chỉ chuỗi Tin cậy cao &amp; Đã xác nhận</option>
                <option value="verified">Chỉ chuỗi Đã xác nhận ✓</option>
                <option value="low">Xem quán Nghi trùng tên (Low)</option>
                <option value="not_a_chain">Xem danh sách Đã loại</option>
                <option value="all">Hiện tất cả (kể cả trùng tên)</option>
              </select>

              <select
                value={tier}
                onChange={(e) => {
                  const val = e.target.value;
                  setTier(val);
                  if (val === "S1" || val === "S2") setMinBranches(1);
                }}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
              >
                <option value="">Tất cả Phân khúc (Tier)</option>
                <option value="A">Tier A (3–15 CN • Ưu tiên)</option>
                <option value="B">Tier B (16–50 CN)</option>
                <option value="C">Tier C (&gt; 50 CN)</option>
                <option value="S2">2 Cửa hàng</option>
                <option value="S1">1 Cửa hàng</option>
              </select>

              <select
                value={salesStatus}
                onChange={(e) => setSalesStatus(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
              >
                <option value="">Tất cả Trạng thái Sales</option>
                {SALES_STATUS_LABELS.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label}
                  </option>
                ))}
              </select>

              <button
                type="button"
                onClick={() => setCity((prev) => (prev === "KEY_HUBS" ? "" : "KEY_HUBS"))}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                  city === "KEY_HUBS"
                    ? "border-emerald-600 bg-emerald-600 text-white shadow-xs"
                    : "border-emerald-200 bg-emerald-50/60 text-emerald-800 hover:bg-emerald-100"
                }`}
              >
                Khu vực trọng điểm (HCM &amp; HN)
              </button>

              <button
                type="button"
                onClick={() => setAssignedTo((prev) => (prev === "mine" ? "" : "mine"))}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                  assignedTo === "mine"
                    ? "border-sky-600 bg-sky-600 text-white shadow-xs"
                    : "border-sky-200 bg-sky-50/70 text-sky-800 hover:bg-sky-100"
                }`}
              >
                Lead của tôi
              </button>

              <button
                type="button"
                onClick={() => setFollowUp((prev) => (prev === "due" ? "" : "due"))}
                className={`inline-flex items-center gap-1 rounded-xl border px-3 py-1.5 text-xs font-semibold transition ${
                  followUp === "due"
                    ? "border-rose-600 bg-rose-600 text-white shadow-xs"
                    : "border-amber-200 bg-amber-50/80 text-amber-800 hover:bg-amber-100"
                }`}
              >
                <Calendar className="h-3.5 w-3.5" />
                Cần gọi hôm nay / Quá hạn
              </button>

              <select
                value={assignedTo}
                onChange={(e) => setAssignedTo(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
              >
                <option value="">Tất cả Phụ trách</option>
                <option value="mine">Lead của tôi</option>
                <option value="unassigned">Chưa phân công</option>
                {(data?.filters.salesReps ?? []).map((rep) => (
                  <option key={rep.id} value={String(rep.id)}>
                    {rep.full_name || rep.email}
                  </option>
                ))}
              </select>

              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
              >
                <option value="KEY_HUBS">Khu vực trọng điểm (HCM &amp; HN • Mặc định)</option>
                <option value="">Toàn quốc (Tất cả Tỉnh/TP)</option>
                {(data?.filters.cities ?? []).map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>

              <select
                value={cuisine}
                onChange={(e) => setCuisine(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
              >
                <option value="">Tất cả Ẩm thực</option>
                {(data?.filters.cuisines ?? []).map((cu) => (
                  <option key={cu} value={cu}>
                    {cu}
                  </option>
                ))}
              </select>

              <select
                value={deliveryApp}
                onChange={(e) => setDeliveryApp(e.target.value)}
                className={`rounded-xl border px-3 py-1.5 text-xs font-semibold focus:border-emerald-500 focus:outline-none ${
                  deliveryApp
                    ? "border-orange-400 bg-orange-50 text-orange-800"
                    : "border-slate-200 bg-white text-slate-700"
                }`}
              >
                <option value="">Tất cả Sàn giao đồ ăn</option>
                <option value="any">Đang bán trên Grab / ShopeeFood</option>
                <option value="both">Có mặt cả Grab &amp; ShopeeFood</option>
                <option value="grabfood">Chỉ lọc có trên GrabFood</option>
                <option value="shopeefood">Chỉ lọc có trên ShopeeFood</option>
              </select>

              {(city || cuisine || tier || salesStatus || assignedTo || followUp || deliveryApp || search) && (
                <button
                  type="button"
                  onClick={() => {
                    setCity("");
                    setCuisine("");
                    setTier("");
                    setSalesStatus("");
                    setAssignedTo("");
                    setFollowUp("");
                    setDeliveryApp("");
                    setSearch("");
                  }}
                  className="text-xs font-medium text-rose-600 hover:underline"
                >
                  Xóa bộ lọc
                </button>
              )}
            </div>
          </div>
        </section>

        {error && (
          <div className="rounded-2xl border border-red-200 bg-red-50 px-5 py-4 text-sm text-red-700">
            <strong>Lỗi kết nối dữ liệu:</strong> {error}
          </div>
        )}

        {/* Main B2B Table */}
        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
          <div className="overflow-x-auto">
            <table className="min-w-full divide-y divide-slate-200 text-left text-sm">
              <thead className="bg-slate-50 text-xs font-semibold uppercase tracking-wider text-slate-500">
                <tr>
                  <th className="w-10 px-3 py-3.5 text-center">#</th>
                  <th className="px-4 py-3.5">
                    <button
                      type="button"
                      onClick={() => toggleSort("display_name")}
                      className="inline-flex items-center gap-1 hover:text-slate-900"
                    >
                      Nhà hàng / Thương hiệu
                      <ArrowUpDown className="h-3.5 w-3.5" />
                    </button>
                  </th>
                  <th className="px-3 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort("branch_count")}
                      className="inline-flex items-center gap-1 hover:text-slate-900"
                    >
                      Chi nhánh
                      <ArrowUpDown className="h-3.5 w-3.5" />
                    </button>
                  </th>
                  <th className="px-3 py-3.5 text-center">Phân khúc</th>
                  <th className="px-3 py-3.5 text-right">
                    <button
                      type="button"
                      onClick={() => toggleSort("lead_score")}
                      className="inline-flex items-center gap-1 hover:text-slate-900"
                    >
                      Lead Score
                      <ArrowUpDown className="h-3.5 w-3.5" />
                    </button>
                  </th>
                  <th className="px-3 py-3.5">Ordering / Liên hệ</th>
                  <th className="px-3 py-3.5">Khu vực</th>
                  <th className="px-3 py-3.5">Trạng thái Sales</th>
                  <th className="w-10 px-3 py-3.5" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {loading && !data ? (
                  Array.from({ length: 6 }).map((_, idx) => (
                    <tr key={idx}>
                      <td colSpan={9} className="px-4 py-4">
                        <div className="h-6 animate-pulse rounded bg-slate-100" />
                      </td>
                    </tr>
                  ))
                ) : brands.length === 0 ? (
                  <tr>
                    <td colSpan={9} className="px-4 py-12 text-center text-slate-500">
                      Không tìm thấy thương hiệu nào phù hợp với bộ lọc hiện tại.
                    </td>
                  </tr>
                ) : (
                  brands.map((brand, idx) => {
                    const tierInfo = TIER_BADGE[brand.tier] || TIER_BADGE.S1;
                    const ordInfo = ORDERING_BADGE[brand.ordering_status] || ORDERING_BADGE.unknown;
                    return (
                      <tr
                        key={brand.id}
                        onClick={() => setSelectedBrandId(brand.id)}
                        className="cursor-pointer transition hover:bg-emerald-50/40"
                      >
                        <td className="px-3 py-3.5 text-center text-xs font-medium text-slate-400">
                          {idx + 1}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <span className="font-semibold text-slate-900">
                              {brand.display_name}
                            </span>
                            {(() => {
                              const cInfo = CONFIDENCE_BADGE[brand.chain_confidence] || CONFIDENCE_BADGE.medium;
                              return (
                                <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${cInfo.cls}`}>
                                  {cInfo.label}
                                </span>
                              );
                            })()}
                          </div>
                          <div className="mt-1 flex flex-wrap items-center gap-1">
                            {brand.cuisines.slice(0, 2).map((c) => (
                              <span
                                key={c}
                                className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600"
                              >
                                {c}
                              </span>
                            ))}
                            {(brand.data_sources || []).map((src) => (
                              <span
                                key={src}
                                className="rounded bg-emerald-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-emerald-700"
                              >
                                {src === "google_places" ? "Google" : src}
                              </span>
                            ))}
                          </div>
                        </td>
                        <td className="px-3 py-3.5 text-right">
                          <span className="inline-flex items-center rounded-full bg-emerald-50 px-2.5 py-0.5 text-sm font-bold tabular-nums text-emerald-700 ring-1 ring-emerald-200">
                            {brand.branch_count}
                          </span>
                        </td>
                        <td className="px-3 py-3.5 text-center">
                          <span
                            className={`inline-block rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${tierInfo.cls}`}
                          >
                            {tierInfo.label}
                          </span>
                        </td>
                        <td className="px-3 py-3.5 text-right tabular-nums">
                          <span
                            className={`font-bold ${
                              brand.lead_score >= 75
                                ? "text-emerald-700"
                                : brand.lead_score >= 55
                                  ? "text-amber-600"
                                  : "text-slate-600"
                            }`}
                          >
                            {brand.lead_score}
                          </span>
                          <span className="text-[11px] text-slate-400">/100</span>
                        </td>
                        <td className="px-3 py-3.5">
                          <div className="flex flex-col gap-1">
                            <div className="flex flex-wrap items-center gap-1">
                              <span
                                className={`inline-flex w-fit items-center rounded-md px-2 py-0.5 text-[11px] font-medium ring-1 ${ordInfo.cls}`}
                              >
                                {ordInfo.label}
                              </span>
                              {brand.tech_stack && (
                                <span className="inline-flex w-fit items-center rounded-md bg-indigo-50 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-700 ring-1 ring-indigo-200">
                                  {brand.tech_stack}
                                </span>
                              )}
                              {brand.on_grabfood && (
                                <a
                                  href={
                                    brand.grabfood_url ||
                                    `https://www.google.com/search?q=${encodeURIComponent(
                                      `site:food.grab.com/vn/vi/restaurant "${brand.display_name}"`
                                    )}`
                                  }
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-emerald-600 px-1.5 py-0.5 text-[10px] font-semibold text-white hover:bg-emerald-700"
                                  title="Đang bán trên GrabFood — Click mở gian hàng"
                                >
                                  GrabFood{brand.grabfood_branches > 1 ? ` (${brand.grabfood_branches})` : ""}
                                </a>
                              )}
                              {brand.on_shopeefood && (
                                <a
                                  href={
                                    brand.shopeefood_url ||
                                    `https://www.google.com/search?q=${encodeURIComponent(
                                      `site:shopeefood.vn "${brand.display_name}"`
                                    )}`
                                  }
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-orange-500 px-1.5 py-0.5 text-[10px] font-semibold text-white hover:bg-orange-600"
                                  title="Đang bán trên ShopeeFood — Click mở gian hàng"
                                >
                                  ShopeeFood{brand.shopeefood_branches > 1 ? ` (${brand.shopeefood_branches})` : ""}
                                </a>
                              )}
                            </div>
                            <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-600">
                              {brand.phone && (() => {
                                const digits = normalizePhoneDigits(brand.phone);
                                return (
                                  <>
                                    <a
                                      href={`tel:${digits}`}
                                      onClick={(e) => e.stopPropagation()}
                                      className="inline-flex items-center gap-0.5 rounded-md bg-emerald-50 px-1.5 py-0.5 font-medium text-emerald-700 ring-1 ring-emerald-200 hover:bg-emerald-100"
                                      title="Gọi ngay"
                                    >
                                      <Phone className="h-3 w-3" />
                                      {brand.phone}
                                    </a>
                                    {digits.length >= 9 && (
                                      <a
                                        href={`https://zalo.me/${digits}`}
                                        target="_blank"
                                        rel="noopener noreferrer"
                                        onClick={(e) => e.stopPropagation()}
                                        className="inline-flex items-center gap-0.5 rounded-md bg-sky-50 px-1.5 py-0.5 font-semibold text-sky-700 ring-1 ring-sky-200 hover:bg-sky-100"
                                        title="Nhắn Zalo 1-click"
                                      >
                                        <MessageCircle className="h-3 w-3" />
                                        Zalo
                                      </a>
                                    )}
                                  </>
                                );
                              })()}
                              <button
                                type="button"
                                onClick={(e) => handleCopyZaloPitch(e, brand)}
                                className={`inline-flex items-center gap-0.5 rounded-md px-1.5 py-0.5 font-semibold ring-1 transition ${
                                  copiedBrandId === brand.id
                                    ? "bg-emerald-600 text-white ring-emerald-600"
                                    : "bg-violet-50 text-violet-700 ring-violet-200 hover:bg-violet-100"
                                }`}
                                title="Copy tin nhắn Zalo cá nhân hóa theo chuỗi này"
                              >
                                {copiedBrandId === brand.id ? (
                                  <>
                                    <Check className="h-3 w-3" />
                                    Đã copy
                                  </>
                                ) : (
                                  <>
                                    <Copy className="h-3 w-3" />
                                    Mẫu Zalo
                                  </>
                                )}
                              </button>
                              {brand.email && (
                                <a
                                  href={`mailto:${brand.email}`}
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-amber-50 px-1.5 py-0.5 font-medium text-amber-800 ring-1 ring-amber-200 hover:bg-amber-100"
                                  title={`Gửi email: ${brand.email}`}
                                >
                                  <Mail className="h-3 w-3" />
                                  {brand.email}
                                </a>
                              )}
                              {brand.facebook_url && (
                                <a
                                  href={brand.facebook_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-blue-50 px-1.5 py-0.5 font-semibold text-blue-700 ring-1 ring-blue-200 hover:bg-blue-100"
                                  title="Mở Facebook Fanpage"
                                >
                                  FB
                                </a>
                              )}
                              {brand.legal_representative && (
                                <span
                                  className="inline-flex items-center gap-0.5 rounded-md bg-emerald-50 px-1.5 py-0.5 font-semibold text-emerald-800 ring-1 ring-emerald-200"
                                  title={brand.company_name ? `${brand.legal_representative} — ${brand.company_name}` : `Người đại diện pháp luật: ${brand.legal_representative}`}
                                >
                                  CEO: {brand.legal_representative}
                                </span>
                              )}
                              {brand.tax_code && (
                                <a
                                  href={`https://masothue.com/Search/?q=${encodeURIComponent(brand.tax_code)}&type=auto`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-slate-700 hover:bg-slate-200"
                                  title={brand.company_name ? `${brand.company_name} — MST: ${brand.tax_code}` : `Tra MST ${brand.tax_code} (Tìm người đại diện pháp luật)`}
                                >
                                  MST: {brand.tax_code}
                                </a>
                              )}
                              {brand.website && (
                                <a
                                  href={brand.website}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-slate-700 hover:bg-slate-200"
                                >
                                  Web
                                  <ExternalLink className="h-3 w-3" />
                                </a>
                              )}
                              <a
                                href={`https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
                                  `${brand.display_name} ${brand.cities[0] || "Vietnam"}`
                                )}`}
                                target="_blank"
                                rel="noopener noreferrer"
                                onClick={(e) => e.stopPropagation()}
                                className="inline-flex items-center gap-0.5 rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-slate-600 hover:bg-slate-200"
                                title="Xem trên Google Maps"
                              >
                                <MapPin className="h-3 w-3" />
                                Maps
                              </a>
                              {!brand.on_grabfood && (
                                <a
                                  href={`https://www.google.com/search?q=${encodeURIComponent(
                                    `site:food.grab.com/vn/vi/restaurant "${brand.display_name}"`
                                  )}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-emerald-700 hover:bg-emerald-50"
                                  title="Tra nhanh trên GrabFood"
                                >
                                  Tra Grab
                                </a>
                              )}
                              {!brand.on_shopeefood && (
                                <a
                                  href={`https://shopeefood.vn/${
                                    (brand.cities[0] || "").toLowerCase().includes("hà nội")
                                      ? "ha-noi"
                                      : "ho-chi-minh"
                                  }/food/danh-sach-dia-diem-giao-tan-noi?q=${encodeURIComponent(
                                    brand.display_name
                                  )}`}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  onClick={(e) => e.stopPropagation()}
                                  className="inline-flex items-center gap-0.5 rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-orange-700 hover:bg-orange-50"
                                  title="Tra nhanh trên ShopeeFood"
                                >
                                  Tra Shopee
                                </a>
                              )}
                            </div>
                          </div>
                        </td>
                        <td className="px-3 py-3.5">
                          <div className="flex flex-wrap gap-1">
                            {brand.cities.slice(0, 2).map((c) => (
                              <span
                                key={c}
                                className="rounded bg-sky-50 px-1.5 py-0.5 text-[11px] font-medium text-sky-700"
                              >
                                {c}
                              </span>
                            ))}
                            {brand.cities.length > 2 && (
                              <span className="text-[11px] text-slate-400">
                                +{brand.cities.length - 2}
                              </span>
                            )}
                          </div>
                        </td>
                        <td
                          className="px-3 py-3.5"
                          onClick={(e) => e.stopPropagation()}
                        >
                          <div className="flex flex-col gap-1.5">
                            <div className="flex items-center gap-1.5">
                              <select
                                value={brand.sales_status}
                                onChange={(e) => handleQuickSalesStatus(e, brand.id)}
                                className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs font-medium text-slate-700 focus:border-emerald-500 focus:outline-none"
                              >
                                {SALES_STATUS_LABELS.map((s) => (
                                  <option key={s.value} value={s.value}>
                                    {s.label}
                                  </option>
                                ))}
                              </select>
                              <button
                                type="button"
                                title="Xác nhận chuỗi thật"
                                onClick={(e) => handleQuickConfidence(e, brand.id, "verified")}
                                className={`rounded-md p-1 transition ${
                                  brand.chain_confidence === "verified"
                                    ? "bg-emerald-600 text-white"
                                    : "border border-slate-200 text-emerald-700 hover:bg-emerald-50"
                                }`}
                              >
                                <Check className="h-3.5 w-3.5" />
                              </button>
                              <button
                                type="button"
                                title="Loại (Trùng tên, không phải chuỗi)"
                                onClick={(e) => handleQuickConfidence(e, brand.id, "not_a_chain")}
                                className="rounded-md border border-slate-200 p-1 text-rose-600 transition hover:bg-rose-50"
                              >
                                <Ban className="h-3.5 w-3.5" />
                              </button>
                            </div>
                            <select
                              value={brand.assigned_to_user_id ? String(brand.assigned_to_user_id) : ""}
                              onChange={(e) => handleQuickAssign(e, brand.id)}
                              className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] font-medium text-slate-600 focus:border-sky-500 focus:bg-white focus:outline-none"
                            >
                              <option value="">Chưa giao Sale</option>
                              {(data?.filters.salesReps ?? []).map((rep) => (
                                <option key={rep.id} value={String(rep.id)}>
                                  👤 {rep.full_name || rep.email}
                                </option>
                              ))}
                            </select>
                            <div className="flex items-center gap-1">
                              <Calendar className="h-3 w-3 shrink-0 text-slate-400" />
                              <input
                                type="date"
                                value={brand.next_follow_up_at ?? ""}
                                onChange={(e) => handleQuickFollowUp(e, brand.id)}
                                title="Ngày hẹn gọi lại"
                                className={`w-full rounded-lg border px-1.5 py-0.5 text-[11px] font-medium focus:outline-none ${
                                  brand.next_follow_up_at &&
                                  brand.next_follow_up_at < todayIso &&
                                  brand.sales_status !== "won" &&
                                  brand.sales_status !== "lost"
                                    ? "border-rose-300 bg-rose-50 text-rose-700"
                                    : brand.next_follow_up_at === todayIso &&
                                        brand.sales_status !== "won" &&
                                        brand.sales_status !== "lost"
                                      ? "border-amber-300 bg-amber-50 text-amber-800"
                                      : "border-slate-200 bg-white text-slate-600"
                                }`}
                              />
                            </div>
                          </div>
                        </td>
                        <td className="px-3 py-3.5 text-right text-slate-400">
                          <ChevronRight className="h-4 w-4" />
                        </td>
                      </tr>
                    );
                  })
                )}
              </tbody>
            </table>
          </div>
          <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50/70 px-4 py-3 text-xs text-slate-500">
            <span>
              Đang hiển thị <strong>{brands.length}</strong> thương hiệu
              {minBranches >= 4 ? " (có hơn 3 chi nhánh)" : ""}
            </span>
            <span>Click vào dòng để cập nhật CRM &amp; xem toàn bộ chi nhánh</span>
          </div>
        </section>
          </>
        )}
      </main>

      <BrandDetailDrawer
        brandId={selectedBrandId}
        onClose={() => setSelectedBrandId(null)}
        onBrandUpdated={fetchBrands}
      />

      <ImportModal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        onSuccess={fetchBrands}
      />

      <ChangePasswordModal
        open={changePwOpen}
        onClose={() => setChangePwOpen(false)}
      />

      <AdminUsersModal
        open={adminUsersOpen}
        onClose={() => setAdminUsersOpen(false)}
      />

      <NotificationSettingsModal
        open={notifySettingsOpen}
        onClose={() => setNotifySettingsOpen(false)}
      />
    </div>
  );
}
