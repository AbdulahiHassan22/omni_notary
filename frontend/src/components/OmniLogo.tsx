import React from "react";

interface OmniLogoProps {
  variant?: "light" | "dark";
  compact?: boolean;
  subtitle?: string;
}

/**
 * Official-style OmniTeckno / OmniOS LLC visual mark:
 * Deep navy (#0F172A), slate (#1E293B), primary accent blue (#2563EB), cyan highlight (#06B6D4).
 */
export function OmniLogo({
  variant = "light",
  compact = false,
  subtitle = "OmniNotary & Legal Services",
}: OmniLogoProps) {
  const isLightText = variant === "light";
  return (
    <div className="flex items-center gap-3 select-none">
      <div className="relative flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-omni-blue via-blue-600 to-omni-cyan shadow-md shadow-blue-900/30">
        <svg viewBox="0 0 36 36" className="h-6 w-6 text-white" fill="none" aria-hidden="true">
          {/* Geometric hexagon-shield representing zero-trust architecture */}
          <path
            d="M18 3L31 10.5V25.5L18 33L5 25.5V10.5L18 3Z"
            stroke="currentColor"
            strokeWidth="2.2"
            strokeLinejoin="round"
          />
          <circle cx="18" cy="18" r="5" stroke="currentColor" strokeWidth="2.2" />
          <path
            d="M18 8V13M18 23V28M9.5 13L13.7 15.5M22.3 20.5L26.5 23M26.5 13L22.3 15.5M13.7 20.5L9.5 23"
            stroke="#E0F2FE"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
        </svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="flex items-center gap-1.5">
            <span
              className={`text-base font-extrabold tracking-tight ${
                isLightText ? "text-white" : "text-omni-navy"
              }`}
            >
              Omni<span className="text-omni-cyan">Teckno</span>
            </span>
            <span
              className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wider ${
                isLightText
                  ? "bg-white/10 text-blue-200 border border-white/15"
                  : "bg-omni-navy/5 text-omni-navy border border-slate-200"
              }`}
            >
              OMNIOS
            </span>
          </div>
          <p
            className={`text-[11px] font-medium ${
              isLightText ? "text-slate-300" : "text-slate-500"
            }`}
          >
            {subtitle}
          </p>
        </div>
      )}
    </div>
  );
}
