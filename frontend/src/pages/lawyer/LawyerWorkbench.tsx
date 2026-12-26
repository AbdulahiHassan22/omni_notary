import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { Lock, Plus, Scale, Search } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { Modal } from "../../components/Modal";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Client, LegalMatter } from "../../types";

export function LawyerWorkbench() {
  const navigate = useNavigate();
  const { notify } = useToast();
  const [matters, setMatters] = useState<LegalMatter[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);

  const [form, setForm] = useState({
    title: "",
    category: "Corporate",
    client: "",
    is_confidential: false,
    description: "",
  });

  const load = async (q = search) => {
    setLoading(true);
    try {
      const [mRes, cRes] = await Promise.all([
        api.get("/matters/", { params: { search: q || undefined } }),
        api.get("/clients/"),
      ]);
      setMatters(mRes.data.results || []);
      const clientList = cRes.data.results || [];
      setClients(clientList);
      if (!form.client && clientList[0]) setForm((f) => ({ ...f, client: clientList[0].id }));
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load("");
  }, []);

  const createMatter = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.post("/matters/", form);
      notify(`Matter ${res.data.matter_number} opened!`, "success");
      setModalOpen(false);
      navigate(`/lawyer/matters/${res.data.id}`);
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Lawyer Workbench</h1>
          <p className="text-sm text-slate-500">
            Track legal matters, conflict checks, tasks, deadlines, and confidential client files.
          </p>
        </div>
        <button onClick={() => setModalOpen(true)} className="omni-btn-primary">
          <Plus className="h-4 w-4" /> Open Legal Matter
        </button>
      </div>

      <div className="flex gap-2">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="omni-input pl-9"
            placeholder="Search matter number, title, or client..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load(search)}
          />
        </div>
        <button onClick={() => load(search)} className="omni-btn-secondary">Search</button>
      </div>

      <DataTable
        loading={loading}
        rows={matters}
        onRowClick={(m) => navigate(`/lawyer/matters/${m.id}`)}
        columns={[
          {
            key: "num",
            header: "Matter # / Title",
            render: (m) => (
              <div>
                <div className="flex items-center gap-1.5">
                  <span className="font-mono text-xs font-bold text-omni-blue">{m.matter_number}</span>
                  {m.is_confidential && (
                    <span className="inline-flex items-center gap-0.5 rounded bg-rose-50 px-1.5 py-0.5 text-[10px] font-bold text-rose-700">
                      <Lock className="h-2.5 w-2.5" /> Confidential
                    </span>
                  )}
                </div>
                <p className="font-semibold text-omni-navy">{m.title}</p>
                <p className="text-[11px] text-slate-500">{m.category}</p>
              </div>
            ),
          },
          { key: "client", header: "Client", render: (m) => m.client_name },
          { key: "lawyer", header: "Lead Counsel", render: (m) => m.responsible_lawyer_name || "Unassigned" },
          { key: "status", header: "Status", render: (m) => <StatusBadge status={m.status} /> },
          {
            key: "tasks",
            header: "Open Tasks",
            render: (m) => (
              <span className="inline-flex items-center gap-1 text-xs font-semibold text-slate-700">
                <Scale className="h-3.5 w-3.5 text-slate-400" />
                {m.open_task_count}
              </span>
            ),
          },
        ]}
      />

      <Modal open={modalOpen} onClose={() => setModalOpen(false)} title="Open New Legal Matter">
        <form onSubmit={createMatter} className="space-y-4">
          <div>
            <label className="omni-label">Matter Title</label>
            <input required className="omni-input" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} />
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label className="omni-label">Client</label>
              <select required className="omni-input" value={form.client} onChange={(e) => setForm({ ...form, client: e.target.value })}>
                {clients.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
              </select>
            </div>
            <div>
              <label className="omni-label">Category</label>
              <input className="omni-input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} />
            </div>
          </div>
          <div>
            <label className="omni-label">Description</label>
            <textarea rows={3} className="omni-input" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
          </div>
          <label className="flex items-center gap-2 text-xs font-semibold text-rose-700">
            <input type="checkbox" checked={form.is_confidential} onChange={(e) => setForm({ ...form, is_confidential: e.target.checked })} />
            Mark as Confidential (Restricted to assigned lawyer &amp; Firm Admin)
          </label>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setModalOpen(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Create Matter</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
