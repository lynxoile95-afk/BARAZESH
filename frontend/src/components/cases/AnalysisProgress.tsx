import React, { useEffect, useRef, useState } from "react";

export type AnalysisProgressStatus = "idle" | "processing" | "done" | "error";

interface AnalysisProgressProps {
  status: AnalysisProgressStatus;
  targetPercent: number;
  stageLabel: string;
  pageDone?: number;
  pageTotal?: number;
  idleHint: string;
  onCancel?: () => void;
}

export const AnalysisProgress: React.FC<AnalysisProgressProps> = ({
  status,
  targetPercent,
  stageLabel,
  pageDone = 0,
  pageTotal = 0,
  idleHint,
  onCancel,
}) => {
  const [displayed, setDisplayed] = useState<number>(status === "idle" ? 0 : targetPercent);
  const displayedRef = useRef(displayed);
  displayedRef.current = displayed;

  useEffect(() => {
    if (status === "idle") {
      setDisplayed(0);
      return;
    }
    if (status === "done") {
      setDisplayed(100);
      return;
    }

    let rafId = 0;
    let lastTime = performance.now();

    const tick = (now: number) => {
      const dt = Math.min(0.1, (now - lastTime) / 1000);
      lastTime = now;

      const cur = displayedRef.current;
      const cap = status === "processing" ? 95 : 100;
      const tgt = Math.min(cap, Math.max(cur, targetPercent));

      let next = cur;
      if (cur < tgt) {
        const gap = tgt - cur;
        const step = Math.min(gap, Math.max(0.8 * dt, Math.min(2.5 * dt, gap * 0.25)));
        next = cur + step;
      } else if (status === "processing" && cur < 95) {
        // Smoothly glide toward 95% (~2.5%/s) while processing, then jump to 100% on done
        next = Math.min(95, cur + 2.5 * dt);
      }

      if (Math.abs(next - cur) > 0.005) {
        setDisplayed(next);
      }
      rafId = requestAnimationFrame(tick);
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [status, targetPercent]);

  const rounded = Math.min(100, Math.max(0, Math.round(displayed)));
  const isProc = status === "processing";
  const isDone = status === "done";
  const isErr = status === "error";

  const barColor = isErr
    ? "bg-amber-600"
    : isDone
      ? "bg-emerald-600"
      : isProc
        ? "bg-[#0f6b78] progress-bar-striped"
        : "bg-stone-300";

  return (
    <div
      className="p-5 rounded-xl text-xs border border-dashed space-y-2.5"
      style={{ borderColor: "var(--color-border)", color: "var(--color-ink-muted)" }}
      dir="rtl"
    >
      <div className="flex items-center justify-between gap-2 font-semibold text-stone-700">
        <span aria-live="polite">
          {status === "idle" ? idleHint : stageLabel}
          {isProc && pageTotal > 0 ? ` — صفحه ${pageDone} از ${pageTotal}` : ""}
        </span>
        <div className="flex items-center gap-3 shrink-0">
          {isProc && onCancel && (
            <button
              type="button"
              onClick={onCancel}
              className="text-xs text-rose-600 hover:underline bg-transparent border-0 cursor-pointer font-semibold"
            >
              لغو
            </button>
          )}
          <span className="tabular-nums font-bold text-[#0f6b78]">{rounded}%</span>
        </div>
      </div>
      <div
        role="progressbar"
        aria-valuenow={rounded}
        aria-valuemin={0}
        aria-valuemax={100}
        className="w-full h-4 rounded-full bg-stone-200 overflow-hidden"
        dir="rtl"
      >
        <div
          className={`h-full rounded-full transition-all duration-400 ease-out ${barColor}`}
          style={{ width: `${displayed.toFixed(2)}%` }}
        />
      </div>
    </div>
  );
};
