interface StatusBadgeProps {
  status: string;
  size?: "sm" | "xs";
}

const COLOR_MAP: Record<string, string> = {
  // Positive / Completed
  VERIFIED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  APPROVED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  COMPLETED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  CONFIRMED: "bg-blue-50 text-blue-700 border-blue-200",
  PAID: "bg-emerald-50 text-emerald-700 border-emerald-200",
  CLEAR: "bg-emerald-50 text-emerald-700 border-emerald-200",
  DONE: "bg-emerald-50 text-emerald-700 border-emerald-200",
  ACTIVE: "bg-blue-50 text-blue-700 border-blue-200",
  READY: "bg-cyan-50 text-cyan-800 border-cyan-200",

  // Pending / Warning
  PENDING: "bg-amber-50 text-amber-700 border-amber-200",
  REQUESTED: "bg-amber-50 text-amber-700 border-amber-200",
  RESCHEDULED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  NEEDS_EVIDENCE: "bg-orange-50 text-orange-700 border-orange-200",
  PARTIALLY_PAID: "bg-amber-50 text-amber-700 border-amber-200",
  CONFLICT_CHECK: "bg-amber-50 text-amber-700 border-amber-200",
  IN_PROGRESS: "bg-blue-50 text-blue-700 border-blue-200",
  IN_REVIEW: "bg-indigo-50 text-indigo-700 border-indigo-200",
  REVIEW: "bg-indigo-50 text-indigo-700 border-indigo-200",
  WAIVED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  ISSUED: "bg-slate-100 text-slate-700 border-slate-200",

  // Negative
  REJECTED: "bg-rose-50 text-rose-700 border-rose-200",
  CANCELLED: "bg-slate-100 text-slate-500 border-slate-200",
  VOIDED: "bg-rose-50 text-rose-700 border-rose-200",
  VOID: "bg-rose-50 text-rose-700 border-rose-200",
  EXPIRED: "bg-rose-50 text-rose-700 border-rose-200",
  REFUNDED: "bg-purple-50 text-purple-700 border-purple-200",
  CONFLICT_CONFIRMED: "bg-rose-50 text-rose-700 border-rose-200",
  URGENT: "bg-rose-50 text-rose-700 border-rose-200",
  HIGH: "bg-orange-50 text-orange-700 border-orange-200",

  // Neutral
  UNVERIFIED: "bg-slate-100 text-slate-600 border-slate-200",
  DRAFT: "bg-slate-100 text-slate-600 border-slate-200",
  INTAKE: "bg-slate-100 text-slate-700 border-slate-200",
  TODO: "bg-slate-100 text-slate-600 border-slate-200",
  MEDIUM: "bg-blue-50 text-blue-700 border-blue-200",
  LOW: "bg-slate-100 text-slate-600 border-slate-200",
  CLOSED: "bg-slate-200 text-slate-700 border-slate-300",
  ARCHIVED: "bg-slate-200 text-slate-600 border-slate-300",

  // Plans
  ENTERPRISE: "bg-omni-navy text-white border-omni-navy",
  PROFESSIONAL: "bg-blue-50 text-blue-700 border-blue-200",
  STARTER: "bg-slate-100 text-slate-700 border-slate-200",
};

export function StatusBadge({ status, size = "sm" }: StatusBadgeProps) {
  const key = (status || "").toUpperCase();
  const cls = COLOR_MAP[key] || "bg-slate-100 text-slate-700 border-slate-200";
  const label = key.replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center whitespace-nowrap rounded-full border font-semibold ${
        size === "xs" ? "px-2 py-0.5 text-[10px]" : "px-2.5 py-0.5 text-[11px]"
      } ${cls}`}
    >
      {label}
    </span>
  );
}
