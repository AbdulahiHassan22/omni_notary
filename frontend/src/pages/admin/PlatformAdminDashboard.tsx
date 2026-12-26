import React, { useEffect, useState } from "react";
import { Building2, Plus, ShieldCheck, ShieldOff, Users } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { Modal } from "../../components/Modal";
import { StatCard } from "../../components/StatCard";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Tenant } from "../../types";

export function PlatformAdminDashboard() {
  const { notify } = useToast();
  const [tenants, setTenants] = useState<Tenant[]>([]);
  const [kpis, setKpis] = useState<any>({});
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    name: "",
    slug: "",
    plan: "PROFESSIONAL",
    tax_rate: "0.0800",
    contact_email: "",
    allow_remote_notarization: true,
    require_witness: false,
    retention_years: 7,
  });

  const load = async () => {
    setLoading(true);
    try {
      const [tRes, rRes] = await Promise.all([api.get("/tenants/"), api.get("/reports/overview/")]);
      setTenants(tRes.data.results || []);
      setKpis(rRes.data.kpis || {});
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createTenant = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/tenants/", {
        name: form.name,
        slug: form.slug.toLowerCase().replace(/[^a-z0-9-]/g, "-"),
        plan: form.plan,
        tax_rate: form.tax_rate,
        contact_email: form.contact_email,
        jurisdiction_config: {
          allow_remote_notarization: form.allow_remote_notarization,
          require_witness: form.require_witness,
          retention_years: Number(form.retention_years),
        },
      });
      notify("Tenant organization provisioned!", "success");
      setModalOpen(false);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const toggleActive = async (tenant: Tenant) => {
    try {
      await api.patch(`/tenants/${tenant.id}/`, { is_active: !tenant.is_active });
      notify(`${tenant.name} updated.`, "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Platform Administration</h1>
          <p className="text-sm text-slate-500">
            Manage subscribed law firms, notary tenants, plans, and jurisdiction compliance rules.
          </p>
        </div>
        <button onClick={() => setModalOpen(true)} className="omni-btn-primary">
          <Plus className="h-4 w-4" />
          Provision Firm Tenant
        </button>
      </div>

      {/* Explicit Privacy Boundary Banner */}
      <div className="flex items-start gap-3 rounded-xl border border-blue-200 bg-blue-50/80 p-4 text-xs text-slate-700">
        <ShieldOff className="mt-0.5 h-5 w-5 shrink-0 text-omni-blue" />
        <div>
          <p className="font-bold text-omni-navy">Zero-Knowledge Privacy Rule Active</p>
          <p className="mt-0.5">
            As a <span className="font-mono font-semibold">PLATFORM_ADMIN</span>, the backend strictly returns{" "}
            <span className="font-mono font-semibold">403 PermissionDenied</span> if you attempt to access tenant-private
            client profiles, identity documents, legal matters, or private messages.
          </p>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="Total Tenants" value={kpis.total_tenants ?? 0} icon={Building2} tone="navy" />
        <StatCard label="Active Firms" value={kpis.active_tenants ?? 0} icon={ShieldCheck} tone="emerald" />
        <StatCard label="Total Users" value={kpis.total_users ?? 0} icon={Users} tone="blue" />
        <StatCard label="System Audit Events" value={kpis.total_audit_events ?? 0} icon={ShieldCheck} tone="cyan" />
      </div>

      <DataTable
        loading={loading}
        rows={tenants}
        columns={[
          {
            key: "name",
            header: "Organization",
            render: (t) => (
              <div>
                <p className="font-bold text-omni-navy">{t.name}</p>
                <p className="font-mono text-xs text-slate-500">/{t.slug}</p>
              </div>
            ),
          },
          { key: "plan", header: "Plan", render: (t) => <StatusBadge status={t.plan} /> },
          {
            key: "jurisdiction",
            header: "Jurisdiction Rules",
            render: (t) => (
              <div className="flex flex-wrap gap-1.5 text-[11px]">
                <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                  Remote: {t.jurisdiction_config?.allow_remote_notarization ? "Yes" : "No"}
                </span>
                <span className="rounded bg-slate-100 px-2 py-0.5 font-medium text-slate-700">
                  Retention: {t.jurisdiction_config?.retention_years ?? 7}y
                </span>
              </div>
            ),
          },
          { key: "tax", header: "Tax Rate", render: (t) => `${(Number(t.tax_rate) * 100).toFixed(2)}%` },
          { key: "users", header: "Users / Offices", render: (t) => `${t.user_count ?? 0} / ${t.office_count ?? 0}` },
          {
            key: "status",
            header: "Status",
            render: (t) => <StatusBadge status={t.is_active ? "ACTIVE" : "CANCELLED"} />,
          },
          {
            key: "actions",
            header: "Actions",
            render: (t) => (
              <button onClick={() => toggleActive(t)} className="omni-btn-secondary px-3 py-1 text-xs">
                {t.is_active ? "Suspend" : "Activate"}
              </button>
            ),
          },
        ]}
      />

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Provision New Tenant">
        <form onSubmit={createTenant} className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="omni-label">Firm Name</label>
              <input required className="omni-input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
            </div>
            <div>
              <label className="omni-label">URL Slug</label>
              <input required className="omni-input" value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} placeholder="apex-notary" />
            </div>
            <div>
              <label className="omni-label">Plan</label>
              <select className="omni-input" value={form.plan} onChange={(e) => setForm({ ...form, plan: e.target.value })}>
                <option value="STARTER">Starter</option>
                <option value="PROFESSIONAL">Professional</option>
                <option value="ENTERPRISE">Enterprise</option>
              </select>
            </div>
            <div>
              <label className="omni-label">Tax Rate (decimal)</label>
              <input className="omni-input" value={form.tax_rate} onChange={(e) => setForm({ ...form, tax_rate: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="omni-label">Contact Email</label>
            <input type="email" className="omni-input" value={form.contact_email} onChange={(e) => setForm({ ...form, contact_email: e.target.value })} />
          </div>
          <div className="flex flex-wrap gap-4 text-xs font-medium text-slate-700">
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.allow_remote_notarization} onChange={(e) => setForm({ ...form, allow_remote_notarization: e.target.checked })} />
              Allow Remote Demo Notarization
            </label>
            <label className="flex items-center gap-2">
              <input type="checkbox" checked={form.require_witness} onChange={(e) => setForm({ ...form, require_witness: e.target.checked })} />
              Require Witness
            </label>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Create Tenant</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
