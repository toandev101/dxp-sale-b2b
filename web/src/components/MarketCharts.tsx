"use client";

import { BarChart3, Layers, MapPin, UtensilsCrossed } from "lucide-react";
import type { MarketChartsData } from "@/lib/types";

interface MarketChartsProps {
  charts: MarketChartsData;
  onSelectCity?: (city: string) => void;
  onSelectTier?: (tier: string) => void;
  onSelectCuisine?: (cuisine: string) => void;
}

const TIER_BAR_COLORS: Record<string, string> = {
  A: "bg-emerald-500",
  B: "bg-sky-500",
  C: "bg-violet-500",
  S2: "bg-amber-500",
  S1: "bg-slate-400",
};

export function MarketCharts({
  charts,
  onSelectCity,
  onSelectTier,
  onSelectCuisine,
}: MarketChartsProps) {
  const maxCityBranches = Math.max(1, ...charts.byCity.map((c) => c.branches));
  const maxTierBrands = Math.max(1, ...charts.byTier.map((t) => t.brands));
  const maxCuisineBrands = Math.max(1, ...charts.byCuisine.map((c) => c.brands));

  return (
    <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      {/* 1. City distribution */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <MapPin className="h-4 w-4 text-sky-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Phân bổ chi nhánh theo Tỉnh/TP
            </h3>
          </div>
          <span className="text-[11px] text-slate-400">Top 8</span>
        </div>
        <div className="space-y-2.5">
          {charts.byCity.length === 0 ? (
            <p className="text-xs text-slate-400">Chưa có dữ liệu</p>
          ) : (
            charts.byCity.map((item) => {
              const pct = Math.max(6, Math.round((item.branches / maxCityBranches) * 100));
              return (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => onSelectCity?.(item.label)}
                  className="group block w-full text-left"
                >
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="truncate font-medium text-slate-700 group-hover:text-emerald-700">
                      {item.label}
                    </span>
                    <span className="shrink-0 tabular-nums text-slate-500">
                      <strong className="text-slate-800">{item.branches}</strong> CN · {item.brands} chuỗi
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-sky-500 transition-all group-hover:bg-emerald-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>

      {/* 2. Opero ICP Tier Breakdown */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Layers className="h-4 w-4 text-emerald-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Phân khúc ICP — Opero Ordering
            </h3>
          </div>
          <BarChart3 className="h-4 w-4 text-slate-300" />
        </div>
        <div className="space-y-3">
          {charts.byTier.map((item) => {
            const pct = Math.max(6, Math.round((item.brands / maxTierBrands) * 100));
            return (
              <button
                key={item.tier}
                type="button"
                onClick={() => onSelectTier?.(item.tier)}
                className="group block w-full text-left"
              >
                <div className="mb-1 flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-700 group-hover:text-emerald-700">
                    {item.label}
                  </span>
                  <span className="tabular-nums text-slate-500">
                    <strong className="text-slate-800">{item.brands}</strong> chuỗi ({item.branches} CN)
                  </span>
                </div>
                <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                  <div
                    className={`h-full rounded-full transition-all ${TIER_BAR_COLORS[item.tier] || "bg-slate-400"}`}
                    style={{ width: `${pct}%` }}
                  />
                </div>
              </button>
            );
          })}
          <p className="pt-1 text-[11px] text-slate-500">
            <strong>Tier A (3–15 CN)</strong> là nhóm ưu tiên cao nhất; <strong>2 Cửa hàng</strong> là nhóm tiềm năng sắp mở chuỗi.
          </p>
        </div>
      </div>

      {/* 3. Top Cuisines */}
      <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <UtensilsCrossed className="h-4 w-4 text-amber-600" />
            <h3 className="text-sm font-semibold text-slate-900">
              Top ngành hàng F&amp;B
            </h3>
          </div>
          <span className="text-[11px] text-slate-400">Theo số chuỗi</span>
        </div>
        <div className="space-y-2.5">
          {charts.byCuisine.length === 0 ? (
            <p className="text-xs text-slate-400">Chưa có dữ liệu</p>
          ) : (
            charts.byCuisine.map((item) => {
              const pct = Math.max(6, Math.round((item.brands / maxCuisineBrands) * 100));
              return (
                <button
                  key={item.label}
                  type="button"
                  onClick={() => onSelectCuisine?.(item.label)}
                  className="group block w-full text-left"
                >
                  <div className="mb-1 flex items-center justify-between text-xs">
                    <span className="truncate font-medium text-slate-700 group-hover:text-emerald-700">
                      {item.label}
                    </span>
                    <span className="shrink-0 tabular-nums text-slate-500">
                      <strong className="text-slate-800">{item.brands}</strong> chuỗi · {item.branches} CN
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full bg-amber-500 transition-all group-hover:bg-emerald-500"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </button>
              );
            })
          )}
        </div>
      </div>
    </section>
  );
}
