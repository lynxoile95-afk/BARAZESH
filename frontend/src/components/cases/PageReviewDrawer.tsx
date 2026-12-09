import React, { useEffect, useState } from "react";
import { ChevronLeft, ChevronRight, RotateCw, X, ZoomIn, ZoomOut, CheckCircle2 } from "lucide-react";

export interface ReviewItem {
  packing_code?: string;
  item_title?: string;
  status?: string;
  discrepancy_type?: string;
  result_text?: string;
  error_probability?: number;
  pl_page?: number | null;
  inv_page?: number | null;
  pl_doc_id?: number | null;
  inv_doc_id?: number | null;
  reviewed?: boolean;
}

interface PageReviewDrawerProps {
  open: boolean;
  items: ReviewItem[];
  currentIndex: number;
  plDocId?: number | null;
  invDocId?: number | null;
  onClose: () => void;
  onNavigate: (newIndex: number) => void;
  onMarkReviewed: (index: number) => void;
}

export const PageReviewDrawer: React.FC<PageReviewDrawerProps> = ({
  open,
  items,
  currentIndex,
  plDocId,
  invDocId,
  onClose,
  onNavigate,
  onMarkReviewed,
}) => {
  const [plZoom, setPlZoom] = useState(1);
  const [invZoom, setInvZoom] = useState(1);
  const [plRot, setPlRot] = useState(0);
  const [invRot, setInvRot] = useState(0);
  const [plPage, setPlPage] = useState(1);
  const [invPage, setInvPage] = useState(1);

  const item = items[currentIndex];

  useEffect(() => {
    if (item) {
      setPlPage(item.pl_page || 1);
      setInvPage(item.inv_page || 1);
      setPlZoom(1);
      setInvZoom(1);
    }
  }, [currentIndex, item]);

  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open || !item) return null;

  const token = typeof window !== "undefined" ? localStorage.getItem("access_token") || "" : "";
  const effectivePlDoc = item.pl_doc_id ?? plDocId;
  const effectiveInvDoc = item.inv_doc_id ?? invDocId;
  const hasPl = Boolean(effectivePlDoc && item.pl_page);
  const hasInv = Boolean(effectiveInvDoc && item.inv_page);

  return (
    <div
      className="fixed inset-0 z-50 bg-black/60 flex items-center justify-center p-2 md:p-4"
      dir="rtl"
      role="dialog"
      aria-modal="true"
    >
      <div className="bg-white rounded-2xl shadow-2xl w-full max-w-6xl h-[92vh] flex flex-col overflow-hidden">
        {/* Header strip */}
        <div className="px-4 py-3 border-b bg-stone-50 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 flex-wrap">
            <span className="font-bold text-sm text-[#0f6b78]">{item.packing_code || "—"}</span>
            <span className="text-xs text-stone-600">{item.item_title || ""}</span>
            <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-amber-100 text-amber-800">
              احتمال خطا: {item.error_probability ?? 0}%
            </span>
            {item.reviewed && (
              <span className="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-100 text-emerald-800">
                بررسی شد
              </span>
            )}
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={currentIndex <= 0}
              onClick={() => onNavigate(currentIndex - 1)}
              className="px-2.5 py-1 rounded-lg border text-xs font-semibold disabled:opacity-40 inline-flex items-center gap-1"
            >
              <ChevronRight className="w-3.5 h-3.5" />
              ردیف قبلی
            </button>
            <button
              type="button"
              disabled={currentIndex >= items.length - 1}
              onClick={() => onNavigate(currentIndex + 1)}
              className="px-2.5 py-1 rounded-lg border text-xs font-semibold disabled:opacity-40 inline-flex items-center gap-1"
            >
              ردیف بعدی
              <ChevronLeft className="w-3.5 h-3.5" />
            </button>
            <button
              type="button"
              onClick={() => onMarkReviewed(currentIndex)}
              className="px-3 py-1 rounded-lg bg-emerald-600 text-white text-xs font-semibold inline-flex items-center gap-1"
            >
              <CheckCircle2 className="w-3.5 h-3.5" />
              تأیید این ردیف (مغایرتی نیست)
            </button>
            <button
              type="button"
              onClick={onClose}
              aria-label="بستن"
              className="p-1.5 rounded-lg hover:bg-stone-200 text-stone-600"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Result banner */}
        {item.result_text && (
          <div className="px-4 py-2 bg-stone-100 border-b text-xs text-stone-700 font-medium">
            {item.result_text}
          </div>
        )}

        {/* Side-by-side panes */}
        <div className="flex-1 grid grid-cols-1 md:grid-cols-2 gap-3 p-3 overflow-hidden bg-stone-100">
          {/* Packing List Pane */}
          <div className="bg-white rounded-xl border flex flex-col overflow-hidden">
            <div className="px-3 py-2 border-b bg-stone-50 flex items-center justify-between text-xs">
              <span className="font-bold text-stone-700">Packing List — صفحه {plPage}</span>
              <div className="flex items-center gap-1.5">
                <button type="button" onClick={() => setPlPage((p) => Math.max(1, p - 1))} className="p-1 border rounded">
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setPlPage((p) => p + 1)} className="p-1 border rounded">
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setPlZoom((z) => Math.min(2.5, z + 0.25))} className="p-1 border rounded">
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setPlZoom((z) => Math.max(0.5, z - 0.25))} className="p-1 border rounded">
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setPlRot((r) => (r + 90) % 360)} className="p-1 border rounded">
                  <RotateCw className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-auto flex items-center justify-center p-3 bg-stone-200/60">
              {hasPl ? (
                <img
                  src={`/api/documents/${effectivePlDoc}/preview.png?page=${plPage}&access_token=${encodeURIComponent(token)}`}
                  alt={`PL page ${plPage}`}
                  className="max-w-full shadow rounded transition-transform"
                  style={{ transform: `scale(${plZoom}) rotate(${plRot}deg)` }}
                />
              ) : (
                <div className="text-xs text-stone-500 font-semibold p-6 text-center">
                  در این مدرک یافت نشد
                </div>
              )}
            </div>
          </div>

          {/* Invoice Pane */}
          <div className="bg-white rounded-xl border flex flex-col overflow-hidden">
            <div className="px-3 py-2 border-b bg-stone-50 flex items-center justify-between text-xs">
              <span className="font-bold text-stone-700">فاکتور خرید — صفحه {invPage}</span>
              <div className="flex items-center gap-1.5">
                <button type="button" onClick={() => setInvPage((p) => Math.max(1, p - 1))} className="p-1 border rounded">
                  <ChevronRight className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setInvPage((p) => p + 1)} className="p-1 border rounded">
                  <ChevronLeft className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setInvZoom((z) => Math.min(2.5, z + 0.25))} className="p-1 border rounded">
                  <ZoomIn className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setInvZoom((z) => Math.max(0.5, z - 0.25))} className="p-1 border rounded">
                  <ZoomOut className="w-3.5 h-3.5" />
                </button>
                <button type="button" onClick={() => setInvRot((r) => (r + 90) % 360)} className="p-1 border rounded">
                  <RotateCw className="w-3.5 h-3.5" />
                </button>
              </div>
            </div>
            <div className="flex-1 overflow-auto flex items-center justify-center p-3 bg-stone-200/60">
              {hasInv ? (
                <img
                  src={`/api/documents/${effectiveInvDoc}/preview.png?page=${invPage}&access_token=${encodeURIComponent(token)}`}
                  alt={`Invoice page ${invPage}`}
                  className="max-w-full shadow rounded transition-transform"
                  style={{ transform: `scale(${invZoom}) rotate(${invRot}deg)` }}
                />
              ) : (
                <div className="text-xs text-stone-500 font-semibold p-6 text-center">
                  در این مدرک یافت نشد
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
