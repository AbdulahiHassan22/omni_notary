import React, { useEffect, useState } from "react";
import {
  Calendar,
  CreditCard,
  Download,
  FileText,
  MessageSquare,
  Scale,
  Send,
  ShieldCheck,
  Upload,
} from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { DataTable } from "../../components/DataTable";
import { FileUploader } from "../../components/FileUploader";
import { Modal } from "../../components/Modal";
import { StatCard } from "../../components/StatCard";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Appointment, DocumentRecord, Invoice, LegalMatter, Message } from "../../types";

export function ClientPortal() {
  const { user, refreshUser } = useAuth();
  const { notify } = useToast();

  const [tab, setTab] = useState<"appointments" | "matters" | "documents" | "invoices" | "messages">("appointments");
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [matters, setMatters] = useState<LegalMatter[]>([]);
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [msgBody, setMsgBody] = useState("");

  const [payInvoice, setPayInvoice] = useState<Invoice | null>(null);
  const [payAmount, setPayAmount] = useState("");
  const [payMethod, setPayMethod] = useState("SIMULATED_CARD");

  const [idModal, setIdModal] = useState(false);
  const [idType, setIdType] = useState("PASSPORT_DEMO");
  const [idMasked, setIdMasked] = useState("PASS-****-");
  const [idFile, setIdFile] = useState<File | null>(null);

  const load = async () => {
    try {
      const [aRes, mRes, dRes, iRes, msgRes] = await Promise.all([
        api.get("/appointments/"),
        api.get("/matters/"),
        api.get("/documents/"),
        api.get("/invoices/"),
        api.get("/messages/"),
      ]);
      setAppointments(aRes.data.results || []);
      setMatters(mRes.data.results || []);
      setDocs(dRes.data.results || []);
      setInvoices(iRes.data.results || []);
      setMessages(msgRes.data.results || []);
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const simulatePayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payInvoice) return;
    try {
      await api.post(`/invoices/${payInvoice.id}/payments/`, {
        amount: payAmount,
        method: payMethod,
        notes: "Simulated client portal payment",
      });
      notify("Simulated payment recorded!", "success");
      setPayInvoice(null);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const uploadIdentity = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user?.client_id) {
      notify("Client profile missing.", "error");
      return;
    }
    const fd = new FormData();
    fd.append("client", user.client_id);
    fd.append("document_type", idType);
    fd.append("document_number_masked", idMasked);
    if (idFile) fd.append("evidence_file", idFile);
    try {
      await api.post("/identity-checks/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      notify("Simulated identity check submitted for review!", "success");
      setIdModal(false);
      setIdFile(null);
      await refreshUser();
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!user?.client_id || !msgBody.trim()) return;
    try {
      await api.post("/messages/", { client: user.client_id, body: msgBody });
      setMsgBody("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const openBalance = invoices.reduce((sum, inv) => sum + Number(inv.balance_due || 0), 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Client Portal</h1>
          <p className="text-sm text-slate-500">
            Track your appointments, legal matters, verified documents, invoices, and messages.
          </p>
        </div>
        <button onClick={() => setIdModal(true)} className="omni-btn-primary text-xs">
          <Upload className="h-4 w-4" /> Submit Simulated ID Check
        </button>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="KYC Status" value={user?.kyc_status || "UNVERIFIED"} icon={ShieldCheck} tone="emerald" />
        <StatCard label="Appointments" value={appointments.length} icon={Calendar} tone="blue" />
        <StatCard label="Documents Vault" value={docs.length} icon={FileText} tone="navy" />
        <StatCard label="Balance Due" value={`$${openBalance.toFixed(2)}`} icon={CreditCard} tone="amber" />
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200">
        {[
          { id: "appointments", label: `Bookings (${appointments.length})`, icon: Calendar },
          { id: "matters", label: `Matters (${matters.length})`, icon: Scale },
          { id: "documents", label: `Downloads (${docs.length})`, icon: FileText },
          { id: "invoices", label: `Invoices (${invoices.length})`, icon: CreditCard },
          { id: "messages", label: `Messages (${messages.length})`, icon: MessageSquare },
        ].map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-semibold transition ${
                tab === t.id ? "border-omni-blue text-omni-blue" : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <Icon className="h-4 w-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {tab === "appointments" && (
        <DataTable
          rows={appointments}
          columns={[
            { key: "ref", header: "Ref #", render: (a) => <span className="font-mono text-xs font-bold text-omni-blue">{a.reference_code}</span> },
            { key: "svc", header: "Service", render: (a) => <span className="font-semibold">{a.service_name}</span> },
            { key: "office", header: "Location", render: (a) => a.office_name },
            { key: "when", header: "Date", render: (a) => new Date(a.scheduled_start).toLocaleString() },
            { key: "status", header: "Status", render: (a) => <StatusBadge status={a.status} /> },
          ]}
        />
      )}

      {tab === "matters" && (
        <DataTable
          rows={matters}
          columns={[
            { key: "num", header: "Matter #", render: (m) => <span className="font-mono text-xs font-bold text-omni-blue">{m.matter_number}</span> },
            { key: "title", header: "Title", render: (m) => <span className="font-semibold text-omni-navy">{m.title}</span> },
            { key: "lawyer", header: "Counsel", render: (m) => m.responsible_lawyer_name || "Assigned soon" },
            { key: "status", header: "Status", render: (m) => <StatusBadge status={m.status} /> },
          ]}
        />
      )}

      {tab === "documents" && (
        <DataTable
          rows={docs}
          columns={[
            { key: "title", header: "Document", render: (d) => <span className="font-semibold text-omni-navy">{d.title}</span> },
            { key: "cat", header: "Category", render: (d) => <StatusBadge status={d.category} size="xs" /> },
            {
              key: "ver",
              header: "Latest Version",
              render: (d) => (
                <span className="font-mono text-xs text-slate-600">
                  v{d.latest_version?.version_number || 0} ({d.latest_version?.signatures?.length || 0} seal/sign)
                </span>
              ),
            },
            {
              key: "dl",
              header: "Download",
              render: (d) =>
                d.latest_version ? (
                  <button
                    onClick={() => downloadProtectedFile(`/documents/versions/${d.latest_version!.id}/download/`, d.latest_version!.original_filename || "document.pdf")}
                    className="omni-btn-primary px-3 py-1 text-xs"
                  >
                    <Download className="h-3.5 w-3.5" /> PDF
                  </button>
                ) : (
                  "—"
                ),
            },
          ]}
        />
      )}

      {tab === "invoices" && (
        <DataTable
          rows={invoices}
          columns={[
            { key: "num", header: "Invoice #", render: (i) => <span className="font-mono text-xs font-bold text-omni-navy">{i.invoice_number}</span> },
            { key: "total", header: "Total", render: (i) => <span className="font-mono font-bold">${i.total_amount}</span> },
            { key: "due", header: "Balance Due", render: (i) => <span className="font-mono font-semibold text-amber-700">${i.balance_due}</span> },
            { key: "status", header: "Status", render: (i) => <StatusBadge status={i.status} /> },
            {
              key: "pay",
              header: "Action",
              render: (i) =>
                Number(i.balance_due) > 0 && i.status !== "PAID" ? (
                  <button
                    onClick={() => { setPayInvoice(i); setPayAmount(i.balance_due); }}
                    className="omni-btn-primary px-3 py-1 text-xs"
                  >
                    <CreditCard className="h-3.5 w-3.5" /> Simulate Payment
                  </button>
                ) : (
                  <span className="text-xs font-semibold text-emerald-700">Settled</span>
                ),
            },
          ]}
        />
      )}

      {tab === "messages" && (
        <div className="omni-card p-5 space-y-4">
          <div className="max-h-72 space-y-2 overflow-y-auto">
            {messages.map((m) => (
              <div key={m.id} className="rounded-lg border border-slate-200 bg-slate-50/70 p-3 text-xs">
                <div className="flex justify-between">
                  <span className="font-bold text-omni-navy">{m.sender_name}</span>
                  <span className="text-[10px] text-slate-400">{new Date(m.created_at).toLocaleString()}</span>
                </div>
                <p className="mt-1 text-slate-700">{m.body}</p>
              </div>
            ))}
          </div>
          <form onSubmit={sendMessage} className="flex gap-2">
            <input className="omni-input flex-1" value={msgBody} onChange={(e) => setMsgBody(e.target.value)} placeholder="Send a message to your legal/notary team..." />
            <button type="submit" className="omni-btn-primary text-xs"><Send className="h-3.5 w-3.5" /> Send</button>
          </form>
        </div>
      )}

      {/* Simulate Payment Modal */}
      <Modal
        open={Boolean(payInvoice)}
        onClose={() => setPayInvoice(null)}
        title={`Simulate Payment — ${payInvoice?.invoice_number || ""}`}
        subtitle="Assessment Prototype: No real card numbers or funds are processed."
      >
        <form onSubmit={simulatePayment} className="space-y-4">
          <div className="rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs font-medium text-amber-900">
            This is a simulated payment sandbox. Never enter real bank or credit card details.
          </div>
          <div>
            <label className="omni-label">Amount ($)</label>
            <input required className="omni-input" value={payAmount} onChange={(e) => setPayAmount(e.target.value)} />
          </div>
          <div>
            <label className="omni-label">Simulated Method</label>
            <select className="omni-input" value={payMethod} onChange={(e) => setPayMethod(e.target.value)}>
              <option value="SIMULATED_CARD">Simulated Card Payment</option>
              <option value="BANK_TRANSFER">Bank Transfer (Demo)</option>
              <option value="CASH">Cash at Office</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setPayInvoice(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Complete Simulated Payment</button>
          </div>
        </form>
      </Modal>

      {/* Simulated ID Upload Modal */}
      <Modal
        open={idModal}
        onClose={() => setIdModal(false)}
        title="Submit Simulated Identity Check"
        subtitle="Use synthetic/masked references only — never upload real national IDs."
      >
        <form onSubmit={uploadIdentity} className="space-y-4">
          <div>
            <label className="omni-label">Document Type</label>
            <select className="omni-input" value={idType} onChange={(e) => setIdType(e.target.value)}>
              <option value="PASSPORT_DEMO">Passport (Simulated/Masked)</option>
              <option value="NATIONAL_ID_DEMO">National ID (Simulated/Masked)</option>
              <option value="DRIVERS_LICENSE_DEMO">Driver's License (Simulated/Masked)</option>
              <option value="CORPORATE_REG">Corporate Registration</option>
            </select>
          </div>
          <div>
            <label className="omni-label">Masked Reference Number</label>
            <input required className="omni-input font-mono" value={idMasked} onChange={(e) => setIdMasked(e.target.value)} placeholder="PASS-****-1234" />
          </div>
          <FileUploader selectedFile={idFile} onFileSelect={setIdFile} label="Optional sample evidence image/PDF" />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setIdModal(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Submit for Review</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
