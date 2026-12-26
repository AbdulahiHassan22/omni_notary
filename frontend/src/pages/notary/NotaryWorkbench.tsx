import React, { useEffect, useState } from "react";
import {
  AlertCircle,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  FilePlus2,
  Lock,
  Plus,
  ShieldCheck,
  Stamp,
  XCircle,
} from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { DataTable } from "../../components/DataTable";
import { FileUploader } from "../../components/FileUploader";
import { Modal } from "../../components/Modal";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { useAuth } from "../../auth/AuthContext";
import { Appointment, IdentityCheck, NotarialAct, NotaryJournalEntry } from "../../types";

export function NotaryWorkbench() {
  const { user } = useAuth();
  const { notify } = useToast();
  const isReceptionist = user?.role === "RECEPTIONIST";
  const [tab, setTab] = useState<"appointments" | "ids" | "acts" | "journal">("appointments");
  const [appointments, setAppointments] = useState<Appointment[]>([]);
  const [idChecks, setIdChecks] = useState<IdentityCheck[]>([]);
  const [acts, setActs] = useState<NotarialAct[]>([]);
  const [journal, setJournal] = useState<NotaryJournalEntry[]>([]);
  const [loading, setLoading] = useState(true);

  const [rejectModal, setRejectModal] = useState<IdentityCheck | null>(null);
  const [rejectReason, setRejectReason] = useState("");

  const [uploadAppt, setUploadAppt] = useState<Appointment | null>(null);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");

  const [correctEntry, setCorrectEntry] = useState<NotaryJournalEntry | null>(null);
  const [corrNote, setCorrNote] = useState("");
  const [corrFee, setCorrFee] = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const aRes = await api.get("/appointments/");
      setAppointments(aRes.data.results || []);
      if (isReceptionist) {
        setIdChecks([]);
        setActs([]);
        setJournal([]);
        return;
      }
      const [iRes, nRes, jRes] = await Promise.all([
        api.get("/identity-checks/"),
        api.get("/notarial-acts/"),
        api.get("/journal-entries/"),
      ]);
      setIdChecks(iRes.data.results || []);
      setActs(nRes.data.results || []);
      setJournal(jRes.data.results || []);
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [isReceptionist]);

  const updateAppointmentStatus = async (appt: Appointment, status: string) => {
    try {
      await api.patch(`/appointments/${appt.id}/`, { status });
      notify(`Appointment ${appt.reference_code} marked ${status}.`, "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const createActFromAppointment = async (appt: Appointment) => {
    try {
      await api.post("/notarial-acts/", {
        appointment: appt.id,
        client: appt.client,
        service: appt.service,
        act_type: appt.service_name.toUpperCase().split(" ")[0],
        participants: [appt.client_name],
        location_text: appt.mode === "REMOTE_DEMO" ? "Remote Demo Session" : appt.office_name,
        status: "READY",
      });
      notify("Notarial act initialized!", "success");
      setTab("acts");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const reviewId = async (check: IdentityCheck, decision: "APPROVED" | "REJECTED", reason = "") => {
    try {
      await api.post(`/identity-checks/${check.id}/review/`, {
        decision,
        rejection_reason: reason,
      });
      notify(`Identity check ${decision.toLowerCase()}.`, "success");
      setRejectModal(null);
      setRejectReason("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const completeAct = async (act: NotarialAct) => {
    try {
      const res = await api.post(`/notarial-acts/${act.id}/complete/`, {
        outcome_notes: "Verified & sealed via OmniNotary Workbench (simulated).",
      });
      notify(`Completed! Journal entry ${res.data.journal_entry.sequence_number} created.`, "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const downloadEvidence = async (check: IdentityCheck) => {
    try {
      await downloadProtectedFile(`/identity-checks/${check.id}/evidence/`, "identity-evidence");
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const handleUploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadAppt || !uploadFile) return;
    const fd = new FormData();
    fd.append("file", uploadFile);
    fd.append("title", uploadTitle || uploadFile.name);
    fd.append("category", "NOTARY");
    fd.append("client", uploadAppt.client);
    fd.append("appointment", uploadAppt.id);
    try {
      await api.post("/documents/upload/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      notify("Document attached to appointment!", "success");
      setUploadAppt(null);
      setUploadFile(null);
      setUploadTitle("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const submitCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!correctEntry) return;
    try {
      const payload: any = { correction_note: corrNote };
      if (corrFee) payload.fee_charged = corrFee;
      await api.post(`/journal-entries/${correctEntry.id}/correct/`, payload);
      notify("Corrective journal entry appended!", "success");
      setCorrectEntry(null);
      setCorrNote("");
      setCorrFee("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const pendingIds = idChecks.filter((i) => i.status === "PENDING").length;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-omni-navy">
          {isReceptionist ? "Appointments & Intake" : "Notary Workbench"}
        </h1>
        <p className="text-sm text-slate-500">
          {isReceptionist
            ? "Schedule appointments, coordinate intake, and collect required documents."
            : "Manage bookings, review simulated KYC IDs, execute 3-gate notarial acts, and inspect the journal."}
        </p>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200">
        {(isReceptionist
          ? [{ id: "appointments", label: `Appointments (${appointments.length})`, icon: CalendarClock }]
          : [
              { id: "appointments", label: `Appointments (${appointments.length})`, icon: CalendarClock },
              { id: "ids", label: `ID Verification (${pendingIds} pending)`, icon: ShieldCheck },
              { id: "acts", label: `Notarial Acts (${acts.length})`, icon: Stamp },
              { id: "journal", label: `Journal (${journal.length})`, icon: BookOpen },
            ]).map((t) => {
          const Icon = t.icon;
          return (
            <button
              key={t.id}
              onClick={() => setTab(t.id as any)}
              className={`inline-flex items-center gap-2 border-b-2 px-4 py-2.5 text-sm font-semibold transition ${
                tab === t.id
                  ? "border-omni-blue text-omni-blue"
                  : "border-transparent text-slate-500 hover:text-slate-800"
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
          loading={loading}
          rows={appointments}
          columns={[
            {
              key: "ref",
              header: "Reference / Service",
              render: (a) => (
                <div>
                  <p className="font-mono text-xs font-bold text-omni-blue">{a.reference_code}</p>
                  <p className="font-semibold text-omni-navy">{a.service_name}</p>
                  <p className="text-[11px] text-slate-500">{a.office_name} · {a.mode.replace("_", " ")}</p>
                </div>
              ),
            },
            {
              key: "client",
              header: isReceptionist ? "Client" : "Client & KYC",
              render: (a) => (
                <div>
                  <p className="font-medium text-slate-800">{a.client_name}</p>
                  {!isReceptionist && <StatusBadge status={a.client_kyc_status} size="xs" />}
                </div>
              ),
            },
            {
              key: "when",
              header: "Scheduled",
              render: (a) => <span className="text-xs text-slate-600">{new Date(a.scheduled_start).toLocaleString()}</span>,
            },
            { key: "docs", header: "Docs", render: (a) => <span className="font-mono text-xs">{a.document_count}</span> },
            { key: "status", header: "Status", render: (a) => <StatusBadge status={a.status} /> },
            {
              key: "actions",
              header: "Actions",
              render: (a) => (
                <div className="flex flex-wrap gap-1.5">
                  {a.status === "REQUESTED" && (
                    <>
                      <button onClick={() => updateAppointmentStatus(a, "CONFIRMED")} className="omni-btn-primary px-2.5 py-1 text-[11px]">
                        Confirm
                      </button>
                      <button onClick={() => updateAppointmentStatus(a, "NEEDS_EVIDENCE")} className="omni-btn-secondary px-2.5 py-1 text-[11px]">
                        Request Evidence
                      </button>
                    </>
                  )}
                  <button onClick={() => { setUploadAppt(a); setUploadTitle(`${a.service_name} Draft`); }} className="omni-btn-secondary px-2.5 py-1 text-[11px]">
                    <FilePlus2 className="h-3 w-3" /> Attach PDF
                  </button>
                  {user?.role === "NOTARY" && a.status === "CONFIRMED" && (
                    <button onClick={() => createActFromAppointment(a)} className="omni-btn-dark px-2.5 py-1 text-[11px]">
                      Start Act
                    </button>
                  )}
                </div>
              ),
            },
          ]}
        />
      )}

      {tab === "ids" && (
        <DataTable
          loading={loading}
          rows={idChecks}
          columns={[
            { key: "client", header: "Client", render: (i) => <span className="font-semibold text-omni-navy">{i.client_name}</span> },
            {
              key: "doc",
              header: "Masked Document",
              render: (i) => (
                <div>
                  <p className="text-xs font-medium">{i.document_type.replace(/_/g, " ")}</p>
                  <p className="font-mono text-xs text-slate-500">{i.document_number_masked}</p>
                  {i.evidence_url && (
                    <button onClick={() => downloadEvidence(i)} className="text-xs font-semibold text-omni-blue underline">
                      Download evidence
                    </button>
                  )}
                </div>
              ),
            },
            { key: "status", header: "Status", render: (i) => <StatusBadge status={i.status} /> },
            {
              key: "reviewer",
              header: "Reviewed By",
              render: (i) => (
                <div className="text-xs text-slate-600">
                  <p>{i.reviewed_by_name || "Pending"}</p>
                  {i.rejection_reason && <p className="text-rose-600">Reason: {i.rejection_reason}</p>}
                </div>
              ),
            },
            {
              key: "actions",
              header: "Actions",
              render: (i) =>
                i.status === "PENDING" ? (
                  <div className="flex gap-1.5">
                    <button onClick={() => reviewId(i, "APPROVED")} className="omni-btn-primary bg-emerald-600 hover:bg-emerald-700 px-2.5 py-1 text-[11px]">
                      <CheckCircle2 className="h-3 w-3" /> Approve
                    </button>
                    <button onClick={() => setRejectModal(i)} className="omni-btn-danger px-2.5 py-1 text-[11px]">
                      <XCircle className="h-3 w-3" /> Reject
                    </button>
                  </div>
                ) : (
                  <span className="text-xs text-slate-400">Simulated Demo</span>
                ),
            },
          ]}
        />
      )}

      {tab === "acts" && (
        <div className="grid gap-4 md:grid-cols-2">
          {acts.map((act) => {
            const assignedNotary = user?.role === "NOTARY" && act.notary === user.id;
            const readyToSeal = assignedNotary && act.has_approved_id && act.attached_document_count > 0 && !["COMPLETED", "VOIDED"].includes(act.status);
            return (
              <div key={act.id} className="omni-card p-5 space-y-4">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-mono text-xs font-bold text-omni-blue">{act.appointment_reference}</p>
                    <h3 className="text-base font-bold text-omni-navy">{act.service_name}</h3>
                    <p className="text-xs text-slate-500">Client: {act.client_name} · {act.location_text}</p>
                  </div>
                  <StatusBadge status={act.status} />
                </div>

                {/* 3-Gate Interactive Checklist */}
                <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 space-y-2 text-xs">
                  <p className="font-bold uppercase tracking-wider text-slate-500 text-[10px]">Completion Gates</p>
                  <div className={`flex items-center gap-2 ${assignedNotary ? "text-emerald-700" : "text-amber-700"}`}>
                    {assignedNotary ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                    <span>Gate 1: Assigned notary ({assignedNotary ? "Pass" : "Required"})</span>
                  </div>
                  <div className={`flex items-center gap-2 ${act.has_approved_id ? "text-emerald-700" : "text-amber-700"}`}>
                    {act.has_approved_id ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                    <span>Gate 2: Approved, non-expired IdentityCheck ({act.has_approved_id ? "Pass" : "Missing"})</span>
                  </div>
                  <div className={`flex items-center gap-2 ${act.attached_document_count > 0 ? "text-emerald-700" : "text-amber-700"}`}>
                    {act.attached_document_count > 0 ? <CheckCircle2 className="h-4 w-4" /> : <AlertCircle className="h-4 w-4" />}
                    <span>Gate 3: DocumentVersion attached ({act.attached_document_count} doc(s))</span>
                  </div>
                </div>

                {act.journal_sequence_number ? (
                  <div className="flex items-center justify-between rounded-lg bg-emerald-50 border border-emerald-200 px-3 py-2 text-xs text-emerald-800">
                    <span className="flex items-center gap-1.5 font-semibold">
                      <Lock className="h-3.5 w-3.5" /> Logged in Journal
                    </span>
                    <span className="font-mono font-bold">{act.journal_sequence_number}</span>
                  </div>
                ) : (
                  user?.role === "NOTARY" && (
                    <button
                      onClick={() => completeAct(act)}
                      className={`w-full ${readyToSeal ? "omni-btn-primary" : "omni-btn-secondary"} text-xs`}
                    >
                      <Stamp className="h-4 w-4" />
                      Complete &amp; Apply Simulated Seal
                    </button>
                  )
                )}
              </div>
            );
          })}
        </div>
      )}

      {tab === "journal" && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 rounded-lg border border-slate-200 bg-omni-navy px-4 py-2.5 text-xs text-slate-200">
            <Lock className="h-4 w-4 text-omni-cyan shrink-0" />
            <span>
              <strong>Append-Only Ledger:</strong> Completed journal entries cannot be edited or deleted (API returns{" "}
              <code className="font-mono text-omni-cyan">403 Forbidden</code>). Corrections append a linked entry.
            </span>
          </div>
          <DataTable
            loading={loading}
            rows={journal}
            columns={[
              {
                key: "seq",
                header: "Sequence #",
                render: (j) => (
                  <div>
                    <p className="font-mono text-xs font-bold text-omni-navy">{j.sequence_number}</p>
                    {j.is_correction && (
                      <span className="text-[10px] font-bold text-amber-700">
                        Corrects {j.previous_sequence_number}
                      </span>
                    )}
                  </div>
                ),
              },
              { key: "act", header: "Act Type", render: (j) => <span className="text-xs font-semibold">{j.act_type}</span> },
              { key: "client", header: "Client", render: (j) => j.client_name },
              { key: "notary", header: "Notary", render: (j) => j.notary_name },
              { key: "idref", header: "ID Reference", render: (j) => <span className="font-mono text-[11px] text-slate-500">{j.id_check_reference || "—"}</span> },
              { key: "fee", header: "Fee", render: (j) => <span className="font-mono font-bold">${j.fee_charged}</span> },
              {
                key: "date",
                header: "Recorded",
                render: (j) => <span className="text-xs text-slate-500">{new Date(j.recorded_at).toLocaleString()}</span>,
              },
              {
                key: "actions",
                header: "Correction",
                render: (j) =>
                  user?.role === "NOTARY" || user?.role === "FIRM_ADMIN" ? (
                    <button
                      onClick={() => { setCorrectEntry(j); setCorrFee(j.fee_charged); }}
                      className="omni-btn-secondary px-2.5 py-1 text-[11px]"
                    >
                      <Plus className="h-3 w-3" /> Append Correction
                    </button>
                  ) : null,
              },
            ]}
          />
        </div>
      )}

      {/* Reject ID Modal */}
      <Modal open={Boolean(rejectModal)} onClose={() => setRejectModal(null)} title="Reject Identity Check">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (rejectModal) reviewId(rejectModal, "REJECTED", rejectReason);
          }}
          className="space-y-4"
        >
          <p className="text-xs text-slate-600">
            Client: <strong>{rejectModal?.client_name}</strong> ({rejectModal?.document_number_masked})
          </p>
          <div>
            <label className="omni-label">Rejection Reason (Required)</label>
            <textarea required rows={3} className="omni-input" value={rejectReason} onChange={(e) => setRejectReason(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setRejectModal(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-danger">Confirm Rejection</button>
          </div>
        </form>
      </Modal>

      {/* Attach PDF Modal */}
      <Modal open={Boolean(uploadAppt)} onClose={() => setUploadAppt(null)} title="Attach Document Version">
        <form onSubmit={handleUploadDoc} className="space-y-4">
          <p className="text-xs text-slate-500">Appointment: <strong className="font-mono">{uploadAppt?.reference_code}</strong></p>
          <div>
            <label className="omni-label">Document Title</label>
            <input required className="omni-input" value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} />
          </div>
          <FileUploader selectedFile={uploadFile} onFileSelect={setUploadFile} />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setUploadAppt(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" disabled={!uploadFile} className="omni-btn-primary">Upload &amp; Attach</button>
          </div>
        </form>
      </Modal>

      {/* Corrective Journal Entry Modal */}
      <Modal open={Boolean(correctEntry)} onClose={() => setCorrectEntry(null)} title={`Corrective Entry for ${correctEntry?.sequence_number || ""}`}>
        <form onSubmit={submitCorrection} className="space-y-4">
          <p className="text-xs text-slate-600">
            Original entries cannot be edited through the API. Submitting creates a new sequential entry linked to{" "}
            <strong className="font-mono">{correctEntry?.sequence_number}</strong>.
          </p>
          <div>
            <label className="omni-label">Adjusted Fee ($)</label>
            <input className="omni-input" value={corrFee} onChange={(e) => setCorrFee(e.target.value)} />
          </div>
          <div>
            <label className="omni-label">Correction Reason (Required)</label>
            <textarea required rows={3} className="omni-input" value={corrNote} onChange={(e) => setCorrNote(e.target.value)} placeholder="Explain what is being amended..." />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCorrectEntry(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Append Corrective Entry</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
