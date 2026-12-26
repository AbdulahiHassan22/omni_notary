import React, { useEffect, useState } from "react";
import { AlertTriangle, Building2, CalendarCheck, DollarSign, Plus, Scale, ShieldAlert, Stamp, Users } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { Modal } from "../../components/Modal";
import { StatCard } from "../../components/StatCard";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Office, Service, User } from "../../types";

export function FirmAdminDashboard() {
  const { notify } = useToast();
  const [tab, setTab] = useState<"overview" | "staff" | "offices" | "services">("overview");
  const [kpis, setKpis] = useState<any>({});
  const [users, setUsers] = useState<User[]>([]);
  const [offices, setOffices] = useState<Office[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [modal, setModal] = useState<"staff" | "office" | "service" | null>(null);

  const [staffForm, setStaffForm] = useState({ email: "", first_name: "", last_name: "", role: "NOTARY", phone: "", password: "DemoPass123!" });
  const [officeForm, setOfficeForm] = useState({ name: "", address: "", city: "", timezone: "UTC", phone: "" });
  const [svcForm, setSvcForm] = useState({ name: "", category: "AFFIDAVIT", description: "", base_fee: "45.00", duration_minutes: 30 });

  const load = async () => {
    try {
      const [rRes, uRes, oRes, sRes] = await Promise.all([
        api.get("/reports/overview/"),
        api.get("/users/"),
        api.get("/offices/"),
        api.get("/services/"),
      ]);
      setKpis(rRes.data.kpis || {});
      setUsers(uRes.data.results || []);
      setOffices(oRes.data.results || []);
      setServices(sRes.data.results || []);
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const submitStaff = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/users/", staffForm);
      notify("Staff member added!", "success");
      setModal(null);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const submitOffice = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/offices/", officeForm);
      notify("Office created!", "success");
      setModal(null);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const submitService = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/services/", svcForm);
      notify("Service added to catalog!", "success");
      setModal(null);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Firm Admin Dashboard</h1>
          <p className="text-sm text-slate-500">Executive KPIs, staff permissions, offices, and service pricing.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => setModal("office")} className="omni-btn-secondary text-xs">
            <Plus className="h-3.5 w-3.5" /> Add Office
          </button>
          <button onClick={() => setModal("service")} className="omni-btn-secondary text-xs">
            <Plus className="h-3.5 w-3.5" /> Add Service
          </button>
          <button onClick={() => setModal("staff")} className="omni-btn-primary text-xs">
            <Plus className="h-3.5 w-3.5" /> Add Staff
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <StatCard label="Revenue" value={`$${kpis.revenue_collected ?? "0.00"}`} icon={DollarSign} tone="emerald" />
        <StatCard label="Appointments" value={kpis.appointments_total ?? 0} icon={CalendarCheck} tone="blue" />
        <StatCard label="Pending IDs" value={kpis.pending_id_checks ?? 0} icon={ShieldAlert} tone="amber" />
        <StatCard label="Active Matters" value={kpis.active_matters ?? 0} icon={Scale} tone="navy" />
        <StatCard label="Overdue Tasks" value={kpis.overdue_tasks ?? 0} icon={AlertTriangle} tone="rose" />
        <StatCard label="Journal Acts" value={kpis.notarial_volume ?? 0} icon={Stamp} tone="cyan" />
      </div>

      <div className="flex gap-2 border-b border-slate-200">
        {[
          { id: "overview", label: "Quick Summary" },
          { id: "staff", label: `Staff (${users.length})` },
          { id: "offices", label: `Offices (${offices.length})` },
          { id: "services", label: `Service Catalog (${services.length})` },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as any)}
            className={`border-b-2 px-4 py-2.5 text-sm font-semibold transition ${
              tab === t.id ? "border-omni-blue text-omni-blue" : "border-transparent text-slate-500 hover:text-slate-800"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "overview" && (
        <div className="grid gap-4 md:grid-cols-3">
          <div className="omni-card p-5">
            <div className="flex items-center gap-2 text-omni-blue"><Users className="h-4 w-4" /><h3 className="text-sm font-bold text-omni-navy">Client Base</h3></div>
            <p className="mt-2 text-3xl font-extrabold text-omni-navy">{kpis.total_clients ?? 0}</p>
            <p className="mt-1 text-xs text-slate-500">Total active clients enrolled inside this tenant.</p>
          </div>
          <div className="omni-card p-5">
            <div className="flex items-center gap-2 text-amber-600"><DollarSign className="h-4 w-4" /><h3 className="text-sm font-bold text-omni-navy">Outstanding Invoices</h3></div>
            <p className="mt-2 text-3xl font-extrabold text-omni-navy">${kpis.invoices_outstanding ?? "0.00"}</p>
            <p className="mt-1 text-xs text-slate-500">Unsettled balances (simulated billing prototype).</p>
          </div>
          <div className="omni-card p-5">
            <div className="flex items-center gap-2 text-emerald-600"><Building2 className="h-4 w-4" /><h3 className="text-sm font-bold text-omni-navy">Branches</h3></div>
            <p className="mt-2 text-3xl font-extrabold text-omni-navy">{offices.length}</p>
            <p className="mt-1 text-xs text-slate-500">Active notary &amp; legal offices serving clients.</p>
          </div>
        </div>
      )}

      {tab === "staff" && (
        <DataTable
          rows={users}
          columns={[
            { key: "name", header: "Name", render: (u) => <span className="font-semibold text-omni-navy">{u.full_name}</span> },
            { key: "email", header: "Email", render: (u) => <span className="font-mono text-xs">{u.email}</span> },
            { key: "role", header: "Role", render: (u) => <StatusBadge status={u.role} /> },
            { key: "office", header: "Office", render: (u) => u.office_name || "—" },
          ]}
        />
      )}

      {tab === "offices" && (
        <DataTable
          rows={offices}
          columns={[
            { key: "name", header: "Office", render: (o) => <span className="font-semibold text-omni-navy">{o.name}</span> },
            { key: "address", header: "Address", render: (o) => `${o.address}, ${o.city}` },
            { key: "phone", header: "Phone", render: (o) => o.phone || "—" },
            { key: "status", header: "Status", render: (o) => <StatusBadge status={o.is_active ? "ACTIVE" : "CANCELLED"} /> },
          ]}
        />
      )}

      {tab === "services" && (
        <DataTable
          rows={services}
          columns={[
            { key: "name", header: "Service", render: (s) => <span className="font-semibold text-omni-navy">{s.name}</span> },
            { key: "cat", header: "Category", render: (s) => <StatusBadge status={s.category} /> },
            { key: "fee", header: "Fee", render: (s) => <span className="font-mono font-bold">${s.base_fee}</span> },
            { key: "dur", header: "Duration", render: (s) => `${s.duration_minutes} mins` },
          ]}
        />
      )}

      <Modal open={modal === "staff"} onClose={() => setModal(null)} title="Add Firm Staff Member">
        <form onSubmit={submitStaff} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="omni-label">First Name</label><input required className="omni-input" value={staffForm.first_name} onChange={(e) => setStaffForm({ ...staffForm, first_name: e.target.value })} /></div>
            <div><label className="omni-label">Last Name</label><input required className="omni-input" value={staffForm.last_name} onChange={(e) => setStaffForm({ ...staffForm, last_name: e.target.value })} /></div>
          </div>
          <div><label className="omni-label">Email</label><input type="email" required className="omni-input" value={staffForm.email} onChange={(e) => setStaffForm({ ...staffForm, email: e.target.value })} /></div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="omni-label">Role</label>
              <select className="omni-input" value={staffForm.role} onChange={(e) => setStaffForm({ ...staffForm, role: e.target.value })}>
                <option value="NOTARY">Notary</option>
                <option value="LAWYER">Lawyer</option>
                <option value="RECEPTIONIST">Receptionist</option>
                <option value="FIRM_ADMIN">Firm Admin</option>
              </select>
            </div>
            <div><label className="omni-label">Phone</label><input className="omni-input" value={staffForm.phone} onChange={(e) => setStaffForm({ ...staffForm, phone: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModal(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Create User</button>
          </div>
        </form>
      </Modal>

      <Modal open={modal === "office"} onClose={() => setModal(null)} title="Add Office Location">
        <form onSubmit={submitOffice} className="space-y-4">
          <div><label className="omni-label">Office Name</label><input required className="omni-input" value={officeForm.name} onChange={(e) => setOfficeForm({ ...officeForm, name: e.target.value })} /></div>
          <div><label className="omni-label">Street Address</label><input required className="omni-input" value={officeForm.address} onChange={(e) => setOfficeForm({ ...officeForm, address: e.target.value })} /></div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="omni-label">City</label><input required className="omni-input" value={officeForm.city} onChange={(e) => setOfficeForm({ ...officeForm, city: e.target.value })} /></div>
            <div><label className="omni-label">Phone</label><input className="omni-input" value={officeForm.phone} onChange={(e) => setOfficeForm({ ...officeForm, phone: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModal(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Save Office</button>
          </div>
        </form>
      </Modal>

      <Modal open={modal === "service"} onClose={() => setModal(null)} title="Add Notary Service">
        <form onSubmit={submitService} className="space-y-4">
          <div><label className="omni-label">Service Name</label><input required className="omni-input" value={svcForm.name} onChange={(e) => setSvcForm({ ...svcForm, name: e.target.value })} /></div>
          <div className="grid gap-3 sm:grid-cols-3">
            <div><label className="omni-label">Category</label>
              <select className="omni-input" value={svcForm.category} onChange={(e) => setSvcForm({ ...svcForm, category: e.target.value })}>
                <option value="AFFIDAVIT">Affidavit</option>
                <option value="ACKNOWLEDGMENT">Acknowledgment</option>
                <option value="CERTIFIED_COPY">Certified Copy</option>
                <option value="WITNESSING">Witnessing</option>
                <option value="CUSTOM">Custom</option>
              </select>
            </div>
            <div><label className="omni-label">Base Fee ($)</label><input required className="omni-input" value={svcForm.base_fee} onChange={(e) => setSvcForm({ ...svcForm, base_fee: e.target.value })} /></div>
            <div><label className="omni-label">Duration (min)</label><input type="number" className="omni-input" value={svcForm.duration_minutes} onChange={(e) => setSvcForm({ ...svcForm, duration_minutes: Number(e.target.value) })} /></div>
          </div>
          <div><label className="omni-label">Description</label><textarea rows={3} className="omni-input" value={svcForm.description} onChange={(e) => setSvcForm({ ...svcForm, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModal(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Create Service</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
