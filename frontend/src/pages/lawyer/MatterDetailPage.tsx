import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  ArrowLeft,
  CalendarClock,
  CheckCircle2,
  Download,
  FilePlus2,
  Lock,
  MessageSquare,
  PenTool,
  Plus,
  Search,
  Send,
} from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { FileUploader } from "../../components/FileUploader";
import { Modal } from "../../components/Modal";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { DocumentRecord, LegalMatter, Message } from "../../types";

const STATUS_FLOW = ["INTAKE", "CONFLICT_CHECK", "ACTIVE", "REVIEW", "CLOSED"];

export function MatterDetailPage() {
  const { id } = useParams();
  const { notify } = useToast();
  const [matter, setMatter] = useState<LegalMatter | null>(null);
  const [docs, setDocs] = useState<DocumentRecord[]>([]);
  const [messages, setMessages] = useState<Message[]>([]);
  const [loading, setLoading] = useState(true);

  const [conflictQuery, setConflictQuery] = useState("");
  const [conflictRes, setConflictRes] = useState("CLEAR");
  const [taskTitle, setTaskTitle] = useState("");
  const [taskPriority, setTaskPriority] = useState("MEDIUM");
  const [taskDue, setTaskDue] = useState("");
  const [deadlineTitle, setDeadlineTitle] = useState("");
  const [deadlineAt, setDeadlineAt] = useState("");
  const [msgBody, setMsgBody] = useState("");
  const [isInternal, setIsInternal] = useState(false);

  const [uploadModal, setUploadModal] = useState(false);
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [uploadTitle, setUploadTitle] = useState("");

  const load = async () => {
    if (!id) return;
    setLoading(true);
    try {
      const [mRes, dRes, msgRes] = await Promise.all([
        api.get(`/matters/${id}/`),
        api.get("/documents/", { params: { matter: id } }),
        api.get("/messages/", { params: { matter: id } }),
      ]);
      setMatter(mRes.data);
      setConflictQuery((prev) => prev || mRes.data.client_name);
      setDocs(dRes.data.results || []);
      setMessages(msgRes.data.results || []);
    } catch (err) {
      notify(extractApiError(err, "Unable to load matter."), "error");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    load();
  }, [id]);

  const transition = async (target: string) => {
    if (!matter) return;
    try {
      await api.post(`/matters/${matter.id}/transition/`, { status: target });
      notify(`Matter transitioned to ${target}.`, "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const runConflict = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!matter) return;
    try {
      const res = await api.post(`/matters/${matter.id}/conflict-checks/`, {
        searched_query: conflictQuery,
        resolution: conflictRes,
        notes: "Executed via Lawyer Workbench conflict checker.",
      });
      notify(`Conflict check recorded (${res.data.matches_found.length} match(es)).`, "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const addTask = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!matter) return;
    try {
      await api.post(`/matters/${matter.id}/tasks/`, {
        title: taskTitle,
        priority: taskPriority,
        due_date: taskDue || null,
      });
      setTaskTitle("");
      setTaskDue("");
      notify("Task added.", "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const toggleTaskDone = async (taskId: string, current: string) => {
    const next = current === "DONE" ? "TODO" : "DONE";
    try {
      await api.patch(`/tasks/${taskId}/`, { status: next });
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const addDeadline = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!matter || !deadlineAt) return;
    try {
      await api.post(`/matters/${matter.id}/deadlines/`, {
        title: deadlineTitle,
        due_at: new Date(deadlineAt).toISOString(),
      });
      setDeadlineTitle("");
      setDeadlineAt("");
      notify("Deadline scheduled.", "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const uploadDoc = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!matter || !uploadFile) return;
    const fd = new FormData();
    fd.append("file", uploadFile);
    fd.append("title", uploadTitle || uploadFile.name);
    fd.append("category", "LEGAL");
    fd.append("client", matter.client);
    fd.append("matter", matter.id);
    try {
      await api.post("/documents/upload/", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      notify("Document uploaded with SHA-256 checksum!", "success");
      setUploadModal(false);
      setUploadFile(null);
      setUploadTitle("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const approveDoc = async (docId: string) => {
    try {
      await api.post(`/documents/${docId}/approve/`, { status: "APPROVED", comments: "Approved by counsel." });
      notify("Document approved.", "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const signDoc = async (docId: string) => {
    try {
      await api.post(`/documents/${docId}/sign/`, { signature_type: "DEMO_ESIGN" });
      notify("Simulated e-Signature recorded!", "success");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!matter || !msgBody.trim()) return;
    try {
      await api.post("/messages/", {
        client: matter.client,
        matter: matter.id,
        body: msgBody,
        is_internal_note: isInternal,
      });
      setMsgBody("");
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  if (loading) return <div className="py-12 text-center text-sm text-slate-500">Loading matter...</div>;
  if (!matter) return <div className="py-12 text-center text-sm text-slate-500">Matter not found or restricted.</div>;

  return (
    <div className="space-y-6">
      <Link to="/lawyer" className="inline-flex items-center gap-1.5 text-xs font-semibold text-omni-blue hover:underline">
        <ArrowLeft className="h-3.5 w-3.5" /> Back to Matters
      </Link>

      <div className="omni-card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="font-mono text-xs font-bold text-omni-blue">{matter.matter_number}</span>
              <StatusBadge status={matter.status} />
              {matter.is_confidential && (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-50 px-2 py-0.5 text-[10px] font-bold text-rose-700 border border-rose-200">
                  <Lock className="h-3 w-3" /> Confidential
                </span>
              )}
            </div>
            <h1 className="mt-2 text-2xl font-extrabold text-omni-navy">{matter.title}</h1>
            <p className="mt-1 text-xs text-slate-500">
              Client: <strong>{matter.client_name}</strong> · Lead Counsel:{" "}
              <strong>{matter.responsible_lawyer_name || "Unassigned"}</strong> · {matter.category}
            </p>
            {matter.description && <p className="mt-3 text-sm text-slate-600">{matter.description}</p>}
          </div>

          <div className="flex flex-wrap gap-1.5">
            {STATUS_FLOW.map((s) => (
              <button
                key={s}
                onClick={() => transition(s)}
                disabled={matter.status === s}
                className={`rounded-lg px-2.5 py-1.5 text-[11px] font-bold transition ${
                  matter.status === s
                    ? "bg-omni-navy text-white"
                    : "border border-slate-200 bg-white text-slate-600 hover:border-omni-blue hover:text-omni-blue"
                }`}
              >
                {s.replace("_", " ")}
              </button>
            ))}
          </div>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Conflict Checker */}
        <div className="omni-card p-5 space-y-4">
          <h2 className="flex items-center gap-2 text-sm font-bold text-omni-navy">
            <Search className="h-4 w-4 text-omni-blue" /> Conflict Check Panel
          </h2>
          <form onSubmit={runConflict} className="flex flex-wrap gap-2">
            <input required className="omni-input flex-1 min-w-[160px]" value={conflictQuery} onChange={(e) => setConflictQuery(e.target.value)} placeholder="Search party / client name" />
            <select className="omni-input w-36" value={conflictRes} onChange={(e) => setConflictRes(e.target.value)}>
              <option value="CLEAR">Clear</option>
              <option value="WAIVED">Waived</option>
              <option value="CONFLICT_CONFIRMED">Conflict Found</option>
            </select>
            <button type="submit" className="omni-btn-primary text-xs">Run &amp; Save</button>
          </form>
          <div className="space-y-2">
            {matter.conflict_checks.map((cc) => (
              <div key={cc.id} className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-omni-navy">Query: "{cc.searched_query}"</span>
                  <StatusBadge status={cc.resolution} size="xs" />
                </div>
                <p className="mt-1 text-slate-500">
                  Matches: {cc.matches_found.length} · By {cc.resolved_by_name || "System"}
                </p>
              </div>
            ))}
          </div>
        </div>

        {/* Deadlines */}
        <div className="omni-card p-5 space-y-4">
          <h2 className="flex items-center gap-2 text-sm font-bold text-omni-navy">
            <CalendarClock className="h-4 w-4 text-amber-600" /> Key Deadlines
          </h2>
          <form onSubmit={addDeadline} className="flex flex-wrap gap-2">
            <input required className="omni-input flex-1 min-w-[150px]" value={deadlineTitle} onChange={(e) => setDeadlineTitle(e.target.value)} placeholder="Deadline title" />
            <input required type="datetime-local" className="omni-input w-48" value={deadlineAt} onChange={(e) => setDeadlineAt(e.target.value)} />
            <button type="submit" className="omni-btn-dark text-xs"><Plus className="h-3.5 w-3.5" /> Add</button>
          </form>
          <div className="space-y-2">
            {matter.deadlines.map((d) => (
              <div key={d.id} className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <span className="font-semibold text-slate-800">{d.title}</span>
                <span className="font-mono text-slate-500">{new Date(d.due_at).toLocaleString()}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Tasks */}
        <div className="omni-card p-5 space-y-4">
          <h2 className="text-sm font-bold text-omni-navy">Matter Tasks ({matter.open_task_count} open)</h2>
          <form onSubmit={addTask} className="flex flex-wrap gap-2">
            <input required className="omni-input flex-1 min-w-[150px]" value={taskTitle} onChange={(e) => setTaskTitle(e.target.value)} placeholder="New task title" />
            <select className="omni-input w-28" value={taskPriority} onChange={(e) => setTaskPriority(e.target.value)}>
              <option value="LOW">Low</option>
              <option value="MEDIUM">Medium</option>
              <option value="HIGH">High</option>
              <option value="URGENT">Urgent</option>
            </select>
            <input type="date" className="omni-input w-36" value={taskDue} onChange={(e) => setTaskDue(e.target.value)} />
            <button type="submit" className="omni-btn-primary text-xs">Add</button>
          </form>
          <div className="space-y-2">
            {matter.tasks.map((t) => (
              <div key={t.id} className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 px-3 py-2 text-xs">
                <div className="flex items-center gap-2 min-w-0">
                  <button
                    onClick={() => toggleTaskDone(t.id, t.status)}
                    className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border ${
                      t.status === "DONE" ? "border-emerald-600 bg-emerald-600 text-white" : "border-slate-300"
                    }`}
                  >
                    {t.status === "DONE" && <CheckCircle2 className="h-3.5 w-3.5" />}
                  </button>
                  <span className={`truncate font-semibold ${t.status === "DONE" ? "line-through text-slate-400" : "text-slate-800"}`}>
                    {t.title}
                  </span>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <StatusBadge status={t.priority} size="xs" />
                  <StatusBadge status={t.status} size="xs" />
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Versioned Documents */}
        <div className="omni-card p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-omni-navy">Documents &amp; Versions ({docs.length})</h2>
            <button onClick={() => setUploadModal(true)} className="omni-btn-primary px-3 py-1.5 text-xs">
              <FilePlus2 className="h-3.5 w-3.5" /> Upload
            </button>
          </div>
          <div className="space-y-2">
            {docs.map((doc) => (
              <div key={doc.id} className="rounded-lg border border-slate-200 p-3 text-xs space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="font-bold text-omni-navy">{doc.title}</p>
                    <p className="font-mono text-[10px] text-slate-500">
                      v{doc.latest_version?.version_number || 0} · {doc.latest_version?.checksum_sha256.slice(0, 12)}...
                    </p>
                  </div>
                  <span className="text-[10px] font-bold text-slate-500">{doc.approvals?.[0]?.status || "NO APPROVAL"}</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {doc.latest_version && (
                    <button
                      onClick={() => downloadProtectedFile(`/documents/versions/${doc.latest_version!.id}/download/`, doc.latest_version!.original_filename || "document.pdf")}
                      className="omni-btn-secondary px-2 py-1 text-[11px]"
                    >
                      <Download className="h-3 w-3" /> Download
                    </button>
                  )}
                  <button onClick={() => approveDoc(doc.id)} className="omni-btn-secondary px-2 py-1 text-[11px]">
                    Approve
                  </button>
                  <button onClick={() => signDoc(doc.id)} className="omni-btn-dark px-2 py-1 text-[11px]">
                    <PenTool className="h-3 w-3" /> Demo Sign
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Messages */}
      <div className="omni-card p-5 space-y-4">
        <h2 className="flex items-center gap-2 text-sm font-bold text-omni-navy">
          <MessageSquare className="h-4 w-4 text-omni-blue" /> Case Messages &amp; Internal Notes
        </h2>
        <div className="max-h-60 space-y-2 overflow-y-auto pr-1">
          {messages.map((m) => (
            <div
              key={m.id}
              className={`rounded-lg border p-3 text-xs ${
                m.is_internal_note ? "border-amber-200 bg-amber-50/70" : "border-slate-200 bg-white"
              }`}
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-omni-navy">
                  {m.sender_name}{" "}
                  {m.is_internal_note && <span className="ml-1 rounded bg-amber-200 px-1.5 py-0.5 text-[10px]">INTERNAL</span>}
                </span>
                <span className="text-[10px] text-slate-400">{new Date(m.created_at).toLocaleString()}</span>
              </div>
              <p className="mt-1 text-slate-700">{m.body}</p>
            </div>
          ))}
        </div>
        <form onSubmit={sendMessage} className="flex flex-wrap items-center gap-2">
          <input className="omni-input flex-1 min-w-[200px]" value={msgBody} onChange={(e) => setMsgBody(e.target.value)} placeholder="Write a message or internal note..." />
          <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600">
            <input type="checkbox" checked={isInternal} onChange={(e) => setIsInternal(e.target.checked)} />
            Internal only
          </label>
          <button type="submit" className="omni-btn-primary text-xs"><Send className="h-3.5 w-3.5" /> Send</button>
        </form>
      </div>

      <Modal open={uploadModal} onClose={() => setUploadModal(false)} title="Upload Legal Document">
        <form onSubmit={uploadDoc} className="space-y-4">
          <div>
            <label className="omni-label">Title</label>
            <input required className="omni-input" value={uploadTitle} onChange={(e) => setUploadTitle(e.target.value)} />
          </div>
          <FileUploader selectedFile={uploadFile} onFileSelect={setUploadFile} />
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setUploadModal(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" disabled={!uploadFile} className="omni-btn-primary">Upload Version</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
