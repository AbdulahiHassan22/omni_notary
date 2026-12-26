import React from "react";
import { LucideIcon } from "lucide-react";

interface StatCardProps {
  label: string;
  value: string | number;
  icon: LucideIcon;
  tone?: "blue" | "navy" | "emerald" | "amber" | "rose" | "cyan";
  hint?: string;
}

const TONE_MAP = {
  blue: "bg-blue-50 text-omni-blue",
  navy: "bg-slate-100 text-omni-navy",
  emerald: "bg-emerald-50 text-emerald-600",
  amber: "bg-amber-50 text-amber-600",
  rose: "bg-rose-50 text-rose-600",
  cyan: "bg-cyan-50 text-cyan-600",
};

export function StatCard({ label, value, icon: Icon, tone = "blue", hint }: StatCardProps) {
  return (
    <div className="omni-card flex items-start justify-between p-5 transition hover:border-slate-300">
      <div className="min-w-0">
        <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">{label}</p>
        <p className="mt-2 truncate text-2xl font-extrabold tracking-tight text-omni-navy">{value}</p>
        {hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
      </div>
      <div className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl ${TONE_MAP[tone]}`}>
        <Icon className="h-5 w-5" />
      </div>
    </div>
  );
}
