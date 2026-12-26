import { useEffect, useState } from "react";
import { Download, Search } from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { useToast } from "../../components/Toast";
import { AuditEvent } from "../../types";

export function AuditLogsPage() {
  const { notify } = useToast();
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const load = async (q = search) => {
    setLoading(true);
    try {
      const res = await api.get("/audit-events/", { params: { search: q || undefined, page_size: 50 } });
      setEvents(res.data.results || []);
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load("");
  }, []);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Audit Events</h1>
          <p className="text-sm text-slate-500">
            Review recorded logins, workflow transitions, downloads, approvals, and payments.
          </p>
        </div>
        <button
          onClick={() => downloadProtectedFile("/audit-events/export/", "omninotary_audit_events.csv")}
          className="omni-btn-dark text-xs"
        >
          <Download className="h-4 w-4" />
          Export CSV
        </button>
      </div>

      <div className="flex gap-2">
        <div className="relative flex-1 max-w-md">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            className="omni-input pl-9"
            placeholder="Filter by action, actor email, or entity..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load(search)}
          />
        </div>
        <button onClick={() => load(search)} className="omni-btn-secondary">Filter</button>
      </div>

      <DataTable
        loading={loading}
        rows={events}
        columns={[
          {
            key: "time",
            header: "Timestamp",
            render: (e) => <span className="font-mono text-xs text-slate-600">{new Date(e.timestamp).toLocaleString()}</span>,
          },
          { key: "tenant", header: "Tenant", render: (e) => <span className="text-xs font-semibold">{e.tenant_name}</span> },
          {
            key: "action",
            header: "Action",
            render: (e) => (
              <span className="rounded bg-omni-navy/5 px-2 py-0.5 font-mono text-[11px] font-bold text-omni-navy">
                {e.action}
              </span>
            ),
          },
          { key: "actor", header: "Actor", render: (e) => <span className="text-xs">{e.actor_email}</span> },
          {
            key: "target",
            header: "Entity",
            render: (e) => <span className="font-mono text-xs text-slate-600">{e.target_model}</span>,
          },
          { key: "ip", header: "IP", render: (e) => <span className="font-mono text-xs text-slate-500">{e.ip_address || "—"}</span> },
        ]}
      />
    </div>
  );
}
