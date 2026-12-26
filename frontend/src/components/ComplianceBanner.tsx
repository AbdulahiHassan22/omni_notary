import { ShieldAlert } from "lucide-react";

export function ComplianceBanner() {
  return (
    <div
      role="banner"
      className="flex items-center justify-center gap-2 border-b border-amber-300/80 bg-amber-50 px-4 py-1.5 text-center text-xs font-semibold text-amber-900"
    >
      <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-600" />
      <span>
        Assessment Prototype — Simulated e-Signatures, KYC, and Payments. Not authorized for regulated legal/notarial execution.
      </span>
    </div>
  );
}
