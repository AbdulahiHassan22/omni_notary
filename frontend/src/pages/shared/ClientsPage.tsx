import React, { useEffect, useState } from "react";
import { Plus, Search } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { Modal } from "../../components/Modal";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Client } from "../../types";

export function ClientsPage() {
  const { notify } = useToast();
  const [clients, setClients] = useState<Client[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    client_type: "INDIVIDUAL",
    full_name: "",
    business_name: "",
    email: "",
    phone: "",
    address: "",
  });

  const load = async (q = search) => {
    setLoading(true);
    try {
      const res = await api.get("/clients/", { params: { search: q || undefined } });
      setClients(res.data.results || []);
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load("");
  }, []);

  const createClient = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/clients/", form);
      notify("Client profile created!", "success");
      setModalOpen(false);
      setForm({ client_type: "INDIVIDUAL", full_name: "", business_name: "", email: "", phone: "", address: "" });
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Clients &amp; Intake</h1>
          <p className="text-sm text-slate-500">Directory of individual and corporate clients with KYC status.</p>
        </div>
        <button onClick={() => setModalOpen(true)} className="omni-btn-primary">
          <Plus className="h-4 w-4" /> New Client Intake
        </button>
      </div>

      <div className="flex gap-2">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="omni-input pl-9"
            placeholder="Search name, company, or email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load(search)}
          />
        </div>
        <button onClick={() => load(search)} className="omni-btn-secondary">Search</button>
      </div>

      <DataTable
        loading={loading}
        rows={clients}
        columns={[
          {
            key: "name",
            header: "Client",
            render: (c) => (
              <div>
                <p className="font-bold text-omni-navy">{c.full_name}</p>
                {c.business_name && <p className="text-xs text-slate-500">{c.business_name}</p>}
              </div>
            ),
          },
          { key: "type", header: "Type", render: (c) => <StatusBadge status={c.client_type} size="xs" /> },
          { key: "contact", header: "Contact", render: (c) => <div className="text-xs"><p>{c.email}</p><p className="text-slate-500">{c.phone}</p></div> },
          { key: "kyc", header: "KYC Status", render: (c) => <StatusBadge status={c.kyc_status} /> },
          {
            key: "idcheck",
            header: "Latest ID Check",
            render: (c) =>
              c.latest_id_check ? (
                <span className="font-mono text-xs text-slate-600">{c.latest_id_check.document_number_masked}</span>
              ) : (
                <span className="text-xs text-slate-400">None</span>
              ),
          },
        ]}
      />

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Client Intake Form">
        <form onSubmit={createClient} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="omni-label">Type</label>
              <select className="omni-input" value={form.client_type} onChange={(e) => setForm({ ...form, client_type: e.target.value })}>
                <option value="INDIVIDUAL">Individual</option>
                <option value="BUSINESS">Business</option>
              </select>
            </div>
            <div>
              <label className="omni-label">Full Name</label>
              <input required className="omni-input" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} />
            </div>
          </div>
          {form.client_type === "BUSINESS" && (
            <div>
              <label className="omni-label">Business Name</label>
              <input className="omni-input" value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
            </div>
          )}
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="omni-label">Email</label>
              <input type="email" required className="omni-input" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} />
            </div>
            <div>
              <label className="omni-label">Phone</label>
              <input className="omni-input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="omni-label">Address</label>
            <textarea rows={2} className="omni-input" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Save Client</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
