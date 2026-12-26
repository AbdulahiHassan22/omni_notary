import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Lock, Mail, ShieldCheck } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { getHomeRouteForRole, useAuth } from "../../auth/AuthContext";
import { ComplianceBanner } from "../../components/ComplianceBanner";
import { OmniLogo } from "../../components/OmniLogo";
import { useToast } from "../../components/Toast";

const DEMO_ACCOUNTS = [
  { label: "Platform Admin", email: "platform@omniteckno.com", desc: "Tenants & Audit (Privacy-Blocked)" },
  { label: "Firm Admin", email: "admin@lexguard.demo", desc: "LexGuard KPIs & Staff" },
  { label: "Notary", email: "notary@lexguard.demo", desc: "ID Queue, Acts & Journal" },
  { label: "Lawyer", email: "lawyer@lexguard.demo", desc: "Matters, Conflicts & Tasks" },
  { label: "Receptionist", email: "reception@lexguard.demo", desc: "Intake & Scheduling" },
  { label: "Client Portal", email: "client@lexguard.demo", desc: "Bookings, Vault & Pay" },
  { label: "Tenant B Admin", email: "admin@aegis.demo", desc: "Aegis Isolation Demo" },
];

export function LoginPage() {
  const { login } = useAuth();
  const { notify } = useToast();
  const navigate = useNavigate();

  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [tenantSlug, setTenantSlug] = useState("lexguard");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      if (mode === "login") {
        const user = await login(email, password);
        notify(`Welcome back, ${user.full_name}`, "success");
        navigate(getHomeRouteForRole(user.role));
      } else {
        await api.post("/auth/register-client/", {
          tenant_slug: tenantSlug,
          email,
          password,
          full_name: fullName,
          phone,
          accept_terms: true,
        });
        const user = await login(email, password);
        notify("Client portal account created!", "success");
        navigate(getHomeRouteForRole(user.role));
      }
    } catch (err) {
      notify(extractApiError(err, "Authentication failed."), "error");
    } finally {
      setBusy(false);
    }
  };

  const quickFill = (demoEmail: string) => {
    setMode("login");
    setEmail(demoEmail);
    setPassword("DemoPass123!");
  };

  return (
    <div className="flex min-h-screen flex-col bg-omni-bg">
      <ComplianceBanner />
      <div className="grid flex-1 lg:grid-cols-12">
        {/* Brand Panel */}
        <div className="relative flex flex-col justify-between overflow-hidden bg-omni-navy p-8 text-white lg:col-span-5 lg:p-12">
          <div className="pointer-events-none absolute -right-24 -top-24 h-80 w-80 rounded-full bg-omni-blue/20 blur-3xl" />
          <div className="pointer-events-none absolute -bottom-24 -left-24 h-80 w-80 rounded-full bg-omni-cyan/15 blur-3xl" />

          <div className="relative z-10">
            <OmniLogo variant="light" />
            <h1 className="mt-10 text-3xl font-extrabold leading-tight tracking-tight sm:text-4xl">
              Multi-Tenant{" "}
              <span className="bg-gradient-to-r from-blue-400 to-omni-cyan bg-clip-text text-transparent">
                Notary &amp; Legal
              </span>{" "}
              Operations
            </h1>
            <p className="mt-4 max-w-md text-sm leading-relaxed text-slate-300">
              Assessment prototype for OmniTeckno / OMNIOS LLC. Explore notarial acts, sequential journals,
              legal matters, versioned documents, and client self-service.
            </p>

            <div className="mt-8 grid grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                <ShieldCheck className="h-4 w-4 text-omni-cyan" />
                <p className="mt-2 font-bold text-white">Tenant Isolation</p>
                <p className="mt-0.5 text-slate-400">Platform admins strictly blocked from private files</p>
              </div>
              <div className="rounded-xl border border-white/10 bg-white/5 p-3.5">
                <Lock className="h-4 w-4 text-omni-cyan" />
                <p className="mt-2 font-bold text-white">Journal &amp; Documents</p>
                <p className="mt-0.5 text-slate-400">API-protected journal entries &amp; versioned files</p>
              </div>
            </div>
          </div>

          <div className="relative z-10 mt-10 flex flex-wrap items-center gap-3 text-xs">
            <Link
              to="/public/lexguard"
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/20 bg-white/10 px-3.5 py-2 font-semibold text-white transition hover:bg-white/20"
            >
              LexGuard Public Booking
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link
              to="/public/aegis"
              className="inline-flex items-center gap-1.5 rounded-lg border border-white/15 bg-transparent px-3.5 py-2 font-semibold text-slate-200 transition hover:bg-white/10"
            >
              Aegis Public Booking
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>

        {/* Auth Form Panel */}
        <div className="flex flex-col items-center justify-center p-6 sm:p-10 lg:col-span-7">
          <div className="w-full max-w-md">
            <div className="omni-card p-6 sm:p-8">
              <div className="mb-6 flex rounded-lg bg-slate-100 p-1">
                <button
                  type="button"
                  onClick={() => setMode("login")}
                  className={`flex-1 rounded-md py-2 text-xs font-bold transition ${
                    mode === "login" ? "bg-white text-omni-navy shadow-sm" : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  Sign In
                </button>
                <button
                  type="button"
                  onClick={() => setMode("register")}
                  className={`flex-1 rounded-md py-2 text-xs font-bold transition ${
                    mode === "register" ? "bg-white text-omni-navy shadow-sm" : "text-slate-500 hover:text-slate-700"
                  }`}
                >
                  Client Registration
                </button>
              </div>

              <h2 className="text-xl font-extrabold text-omni-navy">
                {mode === "login" ? "Access Your Workspace" : "Create Client Portal Account"}
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                {mode === "login"
                  ? "Sign in with your assigned firm credentials or select a demo role below."
                  : "Register for simulated e-Sign, appointment tracking, and document downloads."}
              </p>

              <form onSubmit={handleSubmit} className="mt-5 space-y-4">
                {mode === "register" && (
                  <>
                    <div>
                      <label className="omni-label">Select Firm</label>
                      <select
                        value={tenantSlug}
                        onChange={(e) => setTenantSlug(e.target.value)}
                        className="omni-input"
                      >
                        <option value="lexguard">LexGuard Legal &amp; Notary</option>
                        <option value="aegis">Aegis Corporate Law</option>
                      </select>
                    </div>
                    <div>
                      <label className="omni-label">Full Name</label>
                      <input
                        required
                        className="omni-input"
                        value={fullName}
                        onChange={(e) => setFullName(e.target.value)}
                        placeholder="Alex Morgan"
                      />
                    </div>
                    <div>
                      <label className="omni-label">Phone</label>
                      <input
                        className="omni-input"
                        value={phone}
                        onChange={(e) => setPhone(e.target.value)}
                        placeholder="+1-555-0101"
                      />
                    </div>
                  </>
                )}

                <div>
                  <label className="omni-label">Email Address</label>
                  <div className="relative">
                    <Mail className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="email"
                      required
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="name@omniteckno.com"
                      className="omni-input pl-9"
                    />
                  </div>
                </div>

                <div>
                  <label className="omni-label">Password</label>
                  <div className="relative">
                    <Lock className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                    <input
                      type="password"
                      required
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••"
                      className="omni-input pl-9"
                    />
                  </div>
                </div>

                <button type="submit" disabled={busy} className="omni-btn-primary w-full py-2.5">
                  {busy ? "Authenticating..." : mode === "login" ? "Sign In Securely" : "Create Account"}
                </button>
              </form>
            </div>

            {/* Quick Demo Account Selector */}
            <div className="mt-6 omni-card p-5">
              <div className="mb-3 flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-omni-navy">
                  Quick Demo Accounts
                </h3>
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-700">
                  DemoPass123!
                </span>
              </div>
              <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
                {DEMO_ACCOUNTS.map((acct) => (
                  <button
                    key={acct.email}
                    type="button"
                    onClick={() => quickFill(acct.email)}
                    className={`rounded-lg border px-3 py-2 text-left transition ${
                      email === acct.email
                        ? "border-omni-blue bg-blue-50/70"
                        : "border-slate-200 bg-slate-50/60 hover:border-omni-blue/50 hover:bg-blue-50/30"
                    }`}
                  >
                    <p className="text-xs font-bold text-omni-navy">{acct.label}</p>
                    <p className="truncate font-mono text-[10px] text-slate-500">{acct.email}</p>
                  </button>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
