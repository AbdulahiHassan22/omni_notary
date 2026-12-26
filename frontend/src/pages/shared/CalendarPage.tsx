import { useEffect, useState } from "react";
import { CalendarDays, Clock } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Appointment, Deadline } from "../../types";

interface CalendarItem {
  id: string;
  kind: "APPOINTMENT" | "DEADLINE";
  title: string;
  subtitle: string;
  when: Date;
  status: string;
}

export function CalendarPage() {
  const { notify } = useToast();
  const [items, setItems] = useState<CalendarItem[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    setLoading(true);
    Promise.all([api.get("/appointments/"), api.get("/deadlines/")])
      .then(([aRes, dRes]) => {
        const appts: CalendarItem[] = (aRes.data.results || []).map((a: Appointment) => ({
          id: a.id,
          kind: "APPOINTMENT",
          title: `${a.service_name} — ${a.client_name}`,
          subtitle: `${a.reference_code} · ${a.office_name} (${a.mode.replace("_", " ")})`,
          when: new Date(a.scheduled_start),
          status: a.status,
        }));
        const dls: CalendarItem[] = (dRes.data.results || []).map((d: Deadline) => ({
          id: d.id,
          kind: "DEADLINE",
          title: d.title,
          subtitle: `${d.matter_number || ""} · ${d.matter_title || ""}`,
          when: new Date(d.due_at),
          status: d.is_completed ? "DONE" : "HIGH",
        }));
        setItems([...appts, ...dls].sort((x, y) => x.when.getTime() - y.when.getTime()));
      })
      .catch((err) => notify(extractApiError(err), "error"))
      .finally(() => setLoading(false));
  }, [notify]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-omni-navy">Unified Schedule &amp; Deadlines</h1>
        <p className="text-sm text-slate-500">Chronological timeline of notary appointments and legal matter deadlines.</p>
      </div>

      {loading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading schedule...</div>
      ) : items.length === 0 ? (
        <div className="omni-card p-10 text-center text-sm text-slate-500">No scheduled events yet.</div>
      ) : (
        <div className="space-y-3">
          {items.map((item) => (
            <div key={`${item.kind}-${item.id}`} className="omni-card flex flex-wrap items-center justify-between gap-4 p-4">
              <div className="flex items-start gap-3">
                <div
                  className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                    item.kind === "APPOINTMENT" ? "bg-blue-50 text-omni-blue" : "bg-amber-50 text-amber-600"
                  }`}
                >
                  {item.kind === "APPOINTMENT" ? <CalendarDays className="h-5 w-5" /> : <Clock className="h-5 w-5" />}
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-bold uppercase tracking-wider text-slate-400">
                      {item.kind}
                    </span>
                    <StatusBadge status={item.status} size="xs" />
                  </div>
                  <p className="mt-0.5 text-sm font-bold text-omni-navy">{item.title}</p>
                  <p className="text-xs text-slate-500">{item.subtitle}</p>
                </div>
              </div>
              <div className="text-right font-mono text-xs text-slate-600">
                <p className="font-bold text-omni-navy">{item.when.toLocaleDateString()}</p>
                <p>{item.when.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</p>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
