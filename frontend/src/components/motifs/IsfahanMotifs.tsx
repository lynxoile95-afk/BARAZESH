import React from "react";
import { localizeDigits, Lang } from "../../i18n/formatters";

/**
 * Centralized SVG Ornamental & Architectural Motif System
 * Inspired by Naqsh-e Jahan Square (Sheikh Lotfollah, Imam Mosque & Ali Qapu).
 * Strictly decorative border/header elements — never placed behind body copy.
 */

export const ArenaLogo: React.FC<{ size?: number; className?: string }> = ({
  size = 40,
  className = "",
}) => (
  <img
    src="/zagrous-emblem.png"
    alt="ZAGROUS BARAZESH"
    width={size}
    height={size}
    style={{ width: size, height: size }}
    className={`shrink-0 rounded-xl object-cover shadow-md select-none ${className}`}
  />
);

export const ZagrousLogo = ArenaLogo;

export const ZagrousBrandShowcase: React.FC<{ className?: string }> = ({ className = "" }) => (
  <div
    className={`rounded-2xl overflow-hidden border-2 border-[#C9A227]/80 shadow-xl bg-[#060E1C] ${className}`}
  >
    <img
      src="/zagrous-logo.jpg"
      alt="ZAGROUS BARAZESH — AI-Powered Global Trade Solutions"
      className="w-full h-auto block object-cover select-none"
    />
  </div>
);

export const EslimiCorner: React.FC<{ flipX?: boolean; className?: string }> = ({
  flipX = false,
  className = "",
}) => (
  <svg
    width="84"
    height="84"
    viewBox="0 0 96 96"
    fill="none"
    aria-hidden="true"
    style={{
      opacity: "var(--motif-opacity)",
      transform: flipX ? "scaleX(-1)" : undefined,
    }}
    className={`pointer-events-none select-none hidden sm:block ${className}`}
  >
    <path
      d="M6 6H56C38 14 26 26 18 46C28 36 44 34 54 44C62 52 58 66 46 68C36 70 30 60 36 52C40 47 47 48 48 53"
      stroke="#0E8C9B"
      strokeWidth="2"
      strokeLinecap="round"
    />
    <path
      d="M6 6V56C14 38 26 26 46 18"
      stroke="#C9A227"
      strokeWidth="1.6"
      strokeLinecap="round"
    />
    <circle cx="14" cy="14" r="4" fill="#C9A227" />
    <path d="M64 12L68 16L64 20L60 16Z" fill="#1B3A8C" />
    <path d="M12 64L16 68L12 72L8 68Z" fill="#1B3A8C" />
  </svg>
);

export const GoldRosetteDivider: React.FC<{ className?: string }> = ({ className = "my-5" }) => (
  <div className={`flex items-center gap-3 select-none ${className}`} role="separator" aria-hidden="true">
    <div className="h-px flex-1" style={{ background: "linear-gradient(90deg, transparent, var(--color-gold))" }} />
    <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
      <rect
        x="5"
        y="5"
        width="14"
        height="14"
        transform="rotate(45 12 12)"
        fill="var(--color-turquoise)"
        stroke="var(--color-gold)"
        strokeWidth="1.5"
      />
      <rect x="6.5" y="6.5" width="11" height="11" stroke="var(--color-gold)" strokeWidth="1.2" />
      <circle cx="12" cy="12" r="2.3" fill="var(--color-gold)" />
    </svg>
    <div className="h-px flex-1" style={{ background: "linear-gradient(90deg, var(--color-gold), transparent)" }} />
  </div>
);

/**
 * Repeating Girih 8-pointed Star Tile Frame around featured cards and Login Sanctuary
 */
export const GirihTileFrame: React.FC<{ children: React.ReactNode; className?: string }> = ({
  children,
  className = "",
}) => {
  const patternId = React.useId();
  return (
    <div className={`relative p-[6px] sm:p-[10px] rounded-2xl overflow-hidden ${className}`}>
      <svg
        className="absolute inset-0 w-full h-full pointer-events-none select-none"
        aria-hidden="true"
      >
        <defs>
          <pattern id={patternId} width="28" height="28" patternUnits="userSpaceOnUse">
            <rect width="28" height="28" fill="#1B3A8C" />
            <path
              d="M14 2L17.5 10.5L26 14L17.5 17.5L14 26L10.5 17.5L2 14L10.5 10.5Z"
              fill="#0E8C9B"
              stroke="#C9A227"
              strokeWidth="0.9"
            />
            <circle cx="14" cy="14" r="2.2" fill="#F6EFDF" />
          </pattern>
        </defs>
        <rect width="100%" height="100%" rx="16" fill={`url(#${patternId})`} opacity="0.92" />
      </svg>
      <div
        className="relative rounded-xl overflow-hidden"
        style={{
          backgroundColor: "var(--color-bg-surface)",
          border: "1.5px solid var(--color-gold)",
        }}
      >
        {children}
      </div>
    </div>
  );
};

/**
 * Pointed Persian Arch (قوس جناغی / محراب) Hero Header Banner
 */
export const MihrabBanner: React.FC<{
  title: string;
  subtitle?: string;
  badge?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, badge, actions }) => (
  <div className="relative overflow-hidden rounded-2xl mb-6 shadow-md" style={{ backgroundColor: "var(--color-lapis)" }}>
    {/* Subtle pointed arch geometric crown SVG */}
    <svg
      viewBox="0 0 1200 180"
      preserveAspectRatio="none"
      aria-hidden="true"
      className="absolute inset-0 w-full h-full pointer-events-none opacity-25"
    >
      <path
        d="M0 180 V70 Q320 6 600 2 Q880 6 1200 70 V180 Z"
        fill="#0E8C9B"
      />
      <path
        d="M40 180 V82 Q340 18 600 12 Q860 18 1160 82"
        fill="none"
        stroke="#C9A227"
        strokeWidth="3"
      />
    </svg>
    <EslimiCorner className="absolute top-1 right-1 opacity-25" />
    <EslimiCorner flipX className="absolute top-1 left-1 opacity-25" />

    <div className="relative z-10 px-5 py-6 sm:px-8 sm:py-7 flex flex-col md:flex-row md:items-center md:justify-between gap-4 text-white">
      <div>
        {badge && (
          <span
            className="inline-flex items-center gap-1.5 text-xs font-semibold px-3 py-1 rounded-full mb-2"
            style={{
              backgroundColor: "rgba(14, 140, 155, 0.35)",
              border: "1px solid rgba(201, 162, 39, 0.65)",
              color: "#F6EFDF",
            }}
          >
            {badge}
          </span>
        )}
        <h1 className="text-xl sm:text-2xl md:text-3xl font-display-persian m-0 text-[#F6EFDF]">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-1.5 mb-0 text-sm sm:text-base text-[#DCE7F5] max-w-3xl">
            {subtitle}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5 shrink-0">{actions}</div>}
    </div>
    <div className="h-[3px] w-full" style={{ background: "linear-gradient(90deg, #0E8C9B, #C9A227, #0E8C9B)" }} />
  </div>
);

/**
 * Muqarnas scalloped lower trim for top bar & tab bars
 */
export const MuqarnasTrim: React.FC = () => {
  const pid = React.useId();
  return (
    <svg width="100%" height="8" aria-hidden="true" className="block pointer-events-none select-none">
      <defs>
        <pattern id={pid} width="24" height="8" patternUnits="userSpaceOnUse">
          <path d="M0 0 H24 V2 Q18 8 12 2 Q6 8 0 2 Z" fill="#C9A227" opacity="0.72" />
        </pattern>
      </defs>
      <rect width="100%" height="8" fill={`url(#${pid})`} />
    </svg>
  );
};

/**
 * Toranj Medallion Risk Gauge (ترنج کاشی‌کاری‌شده امتیاز ریسک ۰ تا ۱۰۰)
 */
export const ToranjRiskGauge: React.FC<{
  score: number;
  level: "low" | "medium" | "high" | string;
  lang: Lang;
  size?: number;
}> = ({ score, level, lang, size = 210 }) => {
  const clamped = Math.max(0, Math.min(100, score));
  const ringColor =
    level === "low"
      ? "var(--color-emerald)"
      : level === "medium"
      ? "var(--color-gold)"
      : "var(--color-terracotta)";

  const radius = 66;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference * (1 - clamped / 100);

  const levelText =
    level === "low"
      ? lang === "fa"
        ? "ریسک کم"
        : "LOW RISK"
      : level === "medium"
      ? lang === "fa"
        ? "ریسک متوسط"
        : "MEDIUM RISK"
      : lang === "fa"
      ? "ریسک بالا"
      : "HIGH RISK";

  return (
    <div className="inline-flex flex-col items-center justify-center select-none">
      <svg
        width={size}
        height={size}
        viewBox="0 0 220 220"
        role="img"
        aria-label={`${levelText}: ${clamped} / 100`}
      >
        {/* Scalloped 12-lobed Persian Toranj outer silhouette */}
        <g transform="translate(110,110)">
          {Array.from({ length: 12 }).map((_, idx) => (
            <rect
              key={idx}
              x="-74"
              y="-74"
              width="148"
              height="148"
              rx="28"
              transform={`rotate(${idx * 15})`}
              fill="var(--color-bg-elevated)"
              stroke={ringColor}
              strokeWidth="1.4"
              opacity="0.75"
            />
          ))}
        </g>

        {/* Inner Tile Ring */}
        <circle
          cx="110"
          cy="110"
          r="80"
          fill="var(--color-bg-surface)"
          stroke="var(--color-border)"
          strokeWidth="1.5"
        />

        {/* Background Track */}
        <circle
          cx="110"
          cy="110"
          r={radius}
          fill="none"
          stroke="var(--color-border)"
          strokeWidth="10"
        />

        {/* Dynamic Risk Arc */}
        <circle
          cx="110"
          cy="110"
          r={radius}
          fill="none"
          stroke={ringColor}
          strokeWidth="10"
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={dashOffset}
          transform="rotate(-90 110 110)"
          style={{ transition: "stroke-dashoffset 0.5s ease, stroke 0.3s ease" }}
        />

        {/* Decorative Inner Gold Filigree Circle */}
        <circle
          cx="110"
          cy="110"
          r="52"
          fill="none"
          stroke="var(--color-gold)"
          strokeDasharray="3 4"
          strokeWidth="1.1"
        />

        {/* Score Readout */}
        <text
          x="110"
          y="108"
          textAnchor="middle"
          fill={ringColor}
          fontSize="36"
          fontWeight="700"
        >
          {localizeDigits(clamped, lang)}
        </text>
        <text
          x="110"
          y="128"
          textAnchor="middle"
          fill="var(--color-ink-muted)"
          fontSize="12"
          fontWeight="600"
        >
          {lang === "fa" ? `از ${localizeDigits(100, lang)}` : "/ 100"}
        </text>
        <text
          x="110"
          y="147"
          textAnchor="middle"
          fill={ringColor}
          fontSize="12"
          fontWeight="700"
        >
          {levelText}
        </text>
      </svg>
    </div>
  );
};
