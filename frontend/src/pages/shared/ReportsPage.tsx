import { useEffect, useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Download } from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { useToast } from "../../components/Toast";

const PALETTE = ["#2563EB", "#0F172A", "#06B6D4", "#059669", "#D97706", "#DC2626"];

export function ReportsPage() {
  const { notify } = useToast();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    api
      .get("/reports/overview/")
      .then((res) => setData(res.data))
      .catch((err) => notify(extractApiError(err), "error"));
  }, [notify]);

  const exportCsv = (type: "financial" | "notarial" | "matters") => {
    downloadProtectedFile(`/reports/export/?type=${type}`, `omninotary_${type}_report.csv`);
  };

  if (!data) return <div className="py-12 text-center text-sm text-slate-500">Loading analytics...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Reports &amp; Analytics</h1>
          <p className="text-sm text-slate-500">Operational metrics and downloadable CSV compliance exports.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button onClick={() => exportCsv("notarial")} className="omni-btn-dark text-xs">
            <Download className="h-3.5 w-3.5" /> Notarial CSV
          </button>
          <button onClick={() => exportCsv("financial")} className="omni-btn-secondary text-xs">
            <Download className="h-3.5 w-3.5" /> Financial CSV
          </button>
          <button onClick={() => exportCsv("matters")} className="omni-btn-secondary text-xs">
            <Download className="h-3.5 w-3.5" /> Matters CSV
          </button>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="omni-card p-5">
          <h3 className="mb-4 text-sm font-bold text-omni-navy">Appointments by Status</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.appointments_by_status || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="status" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563EB" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="omni-card p-5">
          <h3 className="mb-4 text-sm font-bold text-omni-navy">Legal Matters by Status</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie
                  data={data.matters_by_status || []}
                  dataKey="count"
                  nameKey="status"
                  outerRadius={90}
                  label
                >
                  {(data.matters_by_status || []).map((_: any, idx: number) => (
                    <Cell key={idx} fill={PALETTE[idx % PALETTE.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="omni-card p-5 lg:col-span-2">
          <h3 className="mb-4 text-sm font-bold text-omni-navy">Notarial Volume by Act Type</h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.notarial_by_type || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="act_type" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#0F172A" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>
    </div>
  );
}
