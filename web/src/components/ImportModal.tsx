"use client";

import { useState } from "react";
import { CheckCircle2, FileJson, Upload, X } from "lucide-react";

interface ImportModalProps {
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function ImportModal({ open, onClose, onSuccess }: ImportModalProps) {
  const [jsonText, setJsonText] = useState("");
  const [fileName, setFileName] = useState("manual-paste.json");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<{
    upsertedBranches: number;
    brandsAffected: number;
  } | null>(null);

  if (!open) return null;

  const handleFileChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setFileName(file.name);
    const text = await file.text();
    setJsonText(text);
    setError(null);
    setResult(null);
  };

  const handleSubmit = async () => {
    setError(null);
    setResult(null);
    let parsed: unknown;
    try {
      parsed = JSON.parse(jsonText);
    } catch {
      setError("JSON không hợp lệ. Vui lòng kiểm tra lại định dạng.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await fetch("/api/import", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ sourceName: fileName, payload: parsed }),
      });
      const data = await res.json();
      if (!res.ok) {
        throw new Error(data.error || "Import thất bại");
      }
      setResult(data);
      onSuccess();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Đã xảy ra lỗi khi import");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-[1px]">
      <div className="w-full max-w-xl rounded-2xl bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-6 py-4">
          <div className="flex items-center gap-2">
            <FileJson className="h-5 w-5 text-emerald-600" />
            <h2 className="text-lg font-semibold text-slate-900">
              Import dữ liệu GrabFood JSON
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

        <div className="space-y-4 px-6 py-5">
          <p className="text-sm text-slate-600">
            Hỗ trợ trực tiếp định dạng response từ{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
              /foodweb/guest/v2/search
            </code>
            ,{" "}
            <code className="rounded bg-slate-100 px-1.5 py-0.5 text-xs">
              /v2/merchants/&#123;id&#125;
            </code>
            , hoặc mảng JSON các nhà hàng. Hệ thống tự động khử trùng lặp và đếm lại số chi nhánh.
          </p>

          <label className="flex cursor-pointer items-center justify-center gap-2 rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-4 py-5 text-sm font-medium text-slate-700 transition hover:border-emerald-400 hover:bg-emerald-50/40">
            <Upload className="h-4 w-4 text-emerald-600" />
            <span>Chọn file .json từ máy ({fileName})</span>
            <input
              type="file"
              accept=".json,application/json"
              onChange={handleFileChange}
              className="hidden"
            />
          </label>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-600">
              Hoặc dán nội dung JSON tại đây:
            </label>
            <textarea
              rows={7}
              value={jsonText}
              onChange={(e) => setJsonText(e.target.value)}
              placeholder='{"searchResult": {"searchMerchants": [...]}}'
              className="w-full rounded-xl border border-slate-300 p-3 font-mono text-xs text-slate-800 focus:border-emerald-500 focus:outline-none focus:ring-2 focus:ring-emerald-500/20"
            />
          </div>

          {error && (
            <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
              {error}
            </div>
          )}

          {result && (
            <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
              <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />
              <span>
                Đã nhập thành công <strong>{result.upsertedBranches}</strong> chi nhánh thuộc{" "}
                <strong>{result.brandsAffected}</strong> thương hiệu.
              </span>
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2 border-t border-slate-200 px-6 py-4">
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Đóng
          </button>
          <button
            type="button"
            disabled={submitting || !jsonText.trim()}
            onClick={handleSubmit}
            className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {submitting ? "Đang import..." : "Import vào PostgreSQL"}
          </button>
        </div>
      </div>
    </div>
  );
}
