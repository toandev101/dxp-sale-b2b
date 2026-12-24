"use client";

import { useEffect, useState } from "react";
import {
  Building2,
  CheckCircle2,
  ExternalLink,
  Globe,
  Mail,
  MapPin,
  Phone,
  Save,
  Star,
  Store,
  X,
} from "lucide-react";
import type { BranchRow, BrandRow, OrderingStatus, SalesStatus } from "@/lib/types";

interface BrandDetailDrawerProps {
  brandId: number | null;
  onClose: () => void;
  onBrandUpdated?: () => void;
}

const SALES_STATUS_OPTIONS: { value: SalesStatus; label: string }[] = [
  { value: "new", label: "Mới (Chưa tiếp cận)" },
  { value: "contacted", label: "Đã liên hệ" },
  { value: "demo", label: "Đã hẹn Demo" },
  { value: "proposal", label: "Đã gửi Proposal" },
  { value: "won", label: "Đã chốt (Won)" },
  { value: "lost", label: "Từ chối / Chưa phù hợp" },
];

const ORDERING_STATUS_OPTIONS: { value: OrderingStatus; label: string }[] = [
  { value: "none", label: "Chưa có Website" },
  { value: "facebook_only", label: "Chỉ có Facebook / MXH" },
  { value: "static_web", label: "Website tĩnh (chưa có đặt món)" },
  { value: "has_ordering", label: "Đã có Web/App Ordering" },
  { value: "unknown", label: "Chưa kiểm tra" },
];

const SOURCE_LABELS: Record<string, string> = {
  grabfood: "GrabFood",
  osm: "OSM",
  google_places: "Google",
};

export function BrandDetailDrawer({
  brandId,
  onClose,
  onBrandUpdated,
}: BrandDetailDrawerProps) {
  const [loading, setLoading] = useState(false);
  const [brand, setBrand] = useState<BrandRow | null>(null);
  const [branches, setBranches] = useState<BranchRow[]>([]);
  const [error, setError] = useState<string | null>(null);

  // Editable B2B CRM form state
  const [salesStatus, setSalesStatus] = useState<SalesStatus>("new");
  const [orderingStatus, setOrderingStatus] = useState<OrderingStatus>("unknown");
  const [phone, setPhone] = useState("");
  const [website, setWebsite] = useState("");
  const [salesNotes, setSalesNotes] = useState("");
  const [saving, setSaving] = useState(false);
  const [savedMsg, setSavedMsg] = useState(false);

  useEffect(() => {
    if (!brandId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    setSavedMsg(false);

    fetch(`/api/brands/${brandId}`)
      .then(async (res) => {
        if (!res.ok) throw new Error("Không thể tải danh sách chi nhánh");
        return res.json();
      })
      .then((data) => {
        if (!cancelled) {
          const b: BrandRow = data.brand;
          setBrand(b);
          setBranches(data.branches || []);
          setSalesStatus(b.sales_status || "new");
          setOrderingStatus(b.ordering_status || "unknown");
          setPhone(b.phone || "");
          setWebsite(b.website || "");
          setSalesNotes(b.sales_notes || "");
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err instanceof Error ? err.message : "Đã có lỗi xảy ra");
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [brandId]);

  const handleSaveCrm = async () => {
    if (!brand) return;
    setSaving(true);
    setSavedMsg(false);
    try {
      const res = await fetch(`/api/brands/${brand.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          sales_status: salesStatus,
          ordering_status: orderingStatus,
          phone,
          website,
          sales_notes: salesNotes,
        }),
      });
      if (!res.ok) throw new Error("Lưu thông tin thất bại");
      const data = await res.json();
      setBrand(data.brand);
      setSavedMsg(true);
      onBrandUpdated?.();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lỗi khi lưu");
    } finally {
      setSaving(false);
    }
  };

  if (!brandId) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-900/40 backdrop-blur-[1px]">
      <div className="fixed inset-0" onClick={onClose} />
      <aside className="relative z-10 flex h-full w-full max-w-2xl flex-col bg-white shadow-2xl">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-5">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-xl font-semibold text-slate-900">
                {brand?.display_name ?? "Chi tiết thương hiệu"}
              </h2>
              {brand && (
                <>
                  <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-700 ring-1 ring-emerald-200">
                    <Store className="h-3.5 w-3.5" />
                    {brand.branch_count} chi nhánh
                  </span>
                  <span className="rounded-full bg-slate-900 px-2.5 py-0.5 text-xs font-semibold text-white">
                    Tier {brand.tier} · Score {brand.lead_score}
                  </span>
                </>
              )}
            </div>
            {brand && (
              <p className="mt-1 text-sm text-slate-500">
                {brand.cities.length > 0 ? brand.cities.join(" • ") : "Chưa rõ khu vực"}
                {brand.avg_rating ? ` · ★ ${brand.avg_rating.toFixed(2)}` : ""}
                {brand.total_votes > 0
                  ? ` (${brand.total_votes.toLocaleString("vi-VN")} đánh giá)`
                  : ""}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Đóng"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 space-y-6 overflow-y-auto px-6 py-5">
          {loading ? (
            <div className="space-y-3">
              {Array.from({ length: 5 }).map((_, i) => (
                <div key={i} className="h-20 animate-pulse rounded-xl bg-slate-100" />
              ))}
            </div>
          ) : error ? (
            <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
              {error}
            </div>
          ) : (
            <>
              {/* Deep B2B Contact & Legal Entity Card */}
              {brand &&
                (brand.email ||
                  brand.hotline ||
                  brand.company_name ||
                  brand.tax_code ||
                  brand.legal_representative ||
                  brand.hq_address ||
                  brand.facebook_url ||
                  brand.instagram_url ||
                  brand.tiktok_url ||
                  brand.zalo_oa_url ||
                  brand.on_grabfood ||
                  brand.on_shopeefood) && (
                  <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                    <h3 className="mb-2.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-700">
                      <Building2 className="h-3.5 w-3.5 text-emerald-600" />
                      Thông tin B2B &amp; Pháp nhân (Tự động làm giàu)
                    </h3>
                    <div className="space-y-1.5 text-xs text-slate-700">
                      {brand.company_name && (
                        <div>
                          <span className="text-slate-500">Công ty: </span>
                          <span className="font-semibold text-slate-900">{brand.company_name}</span>
                        </div>
                      )}
                      {brand.legal_representative && (
                        <div>
                          <span className="text-slate-500">Đại diện pháp luật (CEO): </span>
                          <span className="rounded bg-emerald-100 px-1.5 py-0.5 font-bold text-emerald-900">
                            {brand.legal_representative}
                          </span>
                        </div>
                      )}
                      {brand.hq_address && (
                        <div>
                          <span className="text-slate-500">Trụ sở công ty: </span>
                          <span className="text-slate-700">{brand.hq_address}</span>
                        </div>
                      )}
                      {brand.tax_code && (
                        <div className="flex items-center gap-2">
                          <span className="text-slate-500">Mã số thuế: </span>
                          <span className="font-mono font-semibold text-slate-900">{brand.tax_code}</span>
                          <a
                            href={`https://masothue.com/Search/?q=${encodeURIComponent(brand.tax_code)}&type=auto`}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-0.5 text-[11px] font-semibold text-emerald-700 hover:underline"
                          >
                            Tra người đại diện (CEO)
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      )}
                      {brand.email && (
                        <div className="flex items-center gap-1.5">
                          <Mail className="h-3.5 w-3.5 text-amber-600" />
                          <a
                            href={`mailto:${brand.email}`}
                            className="font-semibold text-amber-800 hover:underline"
                          >
                            {brand.email}
                          </a>
                        </div>
                      )}
                      {brand.hotline && (
                        <div className="flex items-center gap-1.5">
                          <Phone className="h-3.5 w-3.5 text-emerald-600" />
                          <span className="text-slate-500">Hotline tổng đài:</span>
                          <a
                            href={`tel:${brand.hotline.replace(/\D/g, "")}`}
                            className="font-semibold text-emerald-700 hover:underline"
                          >
                            {brand.hotline}
                          </a>
                        </div>
                      )}
                      <div className="flex flex-wrap gap-1.5 pt-1">
                        {brand.facebook_url && (
                          <a
                            href={brand.facebook_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-700 ring-1 ring-blue-200 hover:bg-blue-100"
                          >
                            Facebook Fanpage
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                        {brand.instagram_url && (
                          <a
                            href={brand.instagram_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-pink-50 px-2 py-0.5 text-[11px] font-semibold text-pink-700 ring-1 ring-pink-200 hover:bg-pink-100"
                          >
                            Instagram
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                        {brand.tiktok_url && (
                          <a
                            href={brand.tiktok_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-slate-200 px-2 py-0.5 text-[11px] font-semibold text-slate-800 hover:bg-slate-300"
                          >
                            TikTok
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                        {brand.zalo_oa_url && (
                          <a
                            href={brand.zalo_oa_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-sky-50 px-2 py-0.5 text-[11px] font-semibold text-sky-700 ring-1 ring-sky-200 hover:bg-sky-100"
                          >
                            Zalo OA
                            <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                        {brand.on_grabfood && (
                          <a
                            href={brand.grabfood_url || "#"}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-emerald-600 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-emerald-700"
                          >
                            GrabFood ({brand.grabfood_branches || 1}+)
                          </a>
                        )}
                        {brand.on_shopeefood && (
                          <a
                            href={brand.shopeefood_url || "#"}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 rounded-md bg-orange-500 px-2 py-0.5 text-[11px] font-semibold text-white hover:bg-orange-600"
                          >
                            ShopeeFood ({brand.shopeefood_branches || 1}+)
                          </a>
                        )}
                      </div>
                    </div>
                  </div>
                )}

              {/* B2B Sales CRM Panel for Opero Ordering */}
              <div className="rounded-2xl border border-emerald-200 bg-emerald-50/40 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-slate-900">
                    Hồ sơ Sales B2B — Opero Ordering
                  </h3>
                  {savedMsg && (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Đã lưu
                    </span>
                  )}
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600">
                      Trạng thái Sales
                    </label>
                    <select
                      value={salesStatus}
                      onChange={(e) => setSalesStatus(e.target.value as SalesStatus)}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-emerald-500 focus:outline-none"
                    >
                      {SALES_STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600">
                      Tình trạng Web / Ordering
                    </label>
                    <select
                      value={orderingStatus}
                      onChange={(e) => setOrderingStatus(e.target.value as OrderingStatus)}
                      className="w-full rounded-lg border border-slate-200 bg-white px-2.5 py-2 text-xs text-slate-800 focus:border-emerald-500 focus:outline-none"
                    >
                      {ORDERING_STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600">
                      Số điện thoại / Hotline
                    </label>
                    <div className="relative">
                      <Phone className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="090... / 1900..."
                        className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-800 focus:border-emerald-500 focus:outline-none"
                      />
                    </div>
                  </div>

                  <div>
                    <label className="mb-1 block text-xs font-medium text-slate-600">
                      Website / Fanpage
                    </label>
                    <div className="relative">
                      <Globe className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={website}
                        onChange={(e) => setWebsite(e.target.value)}
                        placeholder="https://..."
                        className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pl-8 pr-3 text-xs text-slate-800 focus:border-emerald-500 focus:outline-none"
                      />
                    </div>
                  </div>
                </div>

                <div className="mt-3">
                  <label className="mb-1 block text-xs font-medium text-slate-600">
                    Ghi chú tiếp cận (Pain point, người liên hệ, lịch hẹn...)
                  </label>
                  <textarea
                    rows={2}
                    value={salesNotes}
                    onChange={(e) => setSalesNotes(e.target.value)}
                    placeholder="VD: Đang phụ thuộc GrabFood 60%, chưa có web đặt món riêng..."
                    className="w-full rounded-lg border border-slate-200 bg-white p-2 text-xs text-slate-800 focus:border-emerald-500 focus:outline-none"
                  />
                </div>

                <div className="mt-3 flex justify-end">
                  <button
                    type="button"
                    disabled={saving}
                    onClick={handleSaveCrm}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-700 disabled:opacity-50"
                  >
                    <Save className="h-3.5 w-3.5" />
                    {saving ? "Đang lưu..." : "Lưu thông tin CRM"}
                  </button>
                </div>
              </div>

              {/* Branches List */}
              <div>
                <h3 className="mb-3 text-sm font-semibold text-slate-900">
                  Danh sách chi nhánh ({branches.length})
                </h3>
                <div className="space-y-2.5">
                  {branches.map((br, idx) => (
                    <div
                      key={br.merchant_id}
                      className="rounded-xl border border-slate-200 bg-slate-50/50 p-3.5 transition hover:border-emerald-300 hover:bg-white"
                    >
                      <div className="flex items-start justify-between gap-4">
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-slate-200 text-[11px] font-semibold text-slate-700">
                              {idx + 1}
                            </span>
                            <h4 className="truncate font-medium text-slate-900">
                              {br.full_name}
                            </h4>
                            <span className="shrink-0 rounded bg-slate-200 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600">
                              {SOURCE_LABELS[br.source] || br.source}
                            </span>
                          </div>

                          <div className="mt-1.5 flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-slate-600">
                            {br.address && (
                              <span className="inline-flex items-center gap-1">
                                <MapPin className="h-3.5 w-3.5 text-slate-400" />
                                {br.address}
                              </span>
                            )}
                            {br.city && (
                              <span className="rounded bg-sky-50 px-1.5 py-0.5 font-medium text-sky-700">
                                {br.city}
                              </span>
                            )}
                            {br.phone && (
                              <span className="inline-flex items-center gap-1 text-slate-600">
                                <Phone className="h-3 w-3 text-slate-400" />
                                {br.phone}
                              </span>
                            )}
                          </div>

                          <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs">
                            {br.rating !== null && (
                              <span className="inline-flex items-center gap-1 font-medium text-amber-600">
                                <Star className="h-3.5 w-3.5 fill-amber-400 text-amber-400" />
                                {br.rating.toFixed(1)}
                                <span className="text-slate-400">
                                  ({br.vote_count.toLocaleString("vi-VN")})
                                </span>
                              </span>
                            )}
                            <span className="font-mono text-[11px] text-slate-400">
                              {br.merchant_id}
                            </span>
                          </div>
                        </div>

                        {br.grab_url && (
                          <a
                            href={br.grab_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-emerald-700 hover:border-emerald-300 hover:bg-emerald-50"
                          >
                            Mở nguồn
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}
        </div>
      </aside>
    </div>
  );
}
