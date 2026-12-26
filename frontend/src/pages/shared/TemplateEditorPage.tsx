import React, { useEffect, useState } from "react";
import { Download, FileText, Plus, Sparkles } from "lucide-react";
import { api, downloadProtectedFile, extractApiError } from "../../api/client";
import { Modal } from "../../components/Modal";
import { StatusBadge } from "../../components/StatusBadge";
import { useToast } from "../../components/Toast";
import { Client, DocumentTemplate } from "../../types";

export function TemplateEditorPage() {
  const { notify } = useToast();
  const [templates, setTemplates] = useState<DocumentTemplate[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [createOpen, setCreateOpen] = useState(false);
  const [genTemplate, setGenTemplate] = useState<DocumentTemplate | null>(null);
  const [genTitle, setGenTitle] = useState("");
  const [genClient, setGenClient] = useState("");
  const [genValues, setGenValues] = useState<Record<string, string>>({});

  const [newTpl, setNewTpl] = useState({
    name: "",
    category: "NOTARY",
    schema_fields: "affiant_name, execution_date, summary",
    body_html: "<p>I, <strong>{{affiant_name}}</strong>, affirm on {{execution_date}}:</p><p>{{summary}}</p>",
  });

  const load = async () => {
    try {
      const [tRes, cRes] = await Promise.all([api.get("/templates/"), api.get("/clients/")]);
      setTemplates(tRes.data.results || []);
      const cl = cRes.data.results || [];
      setClients(cl);
      if (cl[0]) setGenClient(cl[0].id);
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  useEffect(() => {
    load();
  }, []);

  const createTemplate = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("/templates/", {
        name: newTpl.name,
        category: newTpl.category,
        body_html: newTpl.body_html,
        schema_fields: newTpl.schema_fields.split(",").map((s) => s.trim()).filter(Boolean),
      });
      notify("Template created!", "success");
      setCreateOpen(false);
      load();
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  const openGenerator = (tpl: DocumentTemplate) => {
    setGenTemplate(tpl);
    setGenTitle(`${tpl.name} — ${new Date().toLocaleDateString()}`);
    const init: Record<string, string> = {};
    tpl.schema_fields.forEach((f) => (init[f] = ""));
    setGenValues(init);
  };

  const generatePdf = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!genTemplate) return;
    try {
      const res = await api.post(`/templates/${genTemplate.id}/generate/`, {
        title: genTitle,
        context: genValues,
        client: genClient || undefined,
      });
      notify("Branded PDF generated and saved as Document v1!", "success");
      const version = res.data.version;
      await downloadProtectedFile(`/documents/versions/${version.id}/download/`, version.original_filename || "generated.pdf");
      setGenTemplate(null);
    } catch (err) {
      notify(extractApiError(err), "error");
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-extrabold text-omni-navy">Document Templates &amp; PDF Generator</h1>
          <p className="text-sm text-slate-500">
            Create reusable <code className="font-mono">{"{{placeholder}}"}</code> templates and generate live OmniTeckno-branded PDFs.
          </p>
        </div>
        <button onClick={() => setCreateOpen(true)} className="omni-btn-primary">
          <Plus className="h-4 w-4" /> New Template
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {templates.map((tpl) => (
          <div key={tpl.id} className="omni-card flex flex-col justify-between p-5 space-y-4">
            <div>
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-omni-blue">
                  <FileText className="h-4 w-4" />
                  <h3 className="text-base font-bold text-omni-navy">{tpl.name}</h3>
                </div>
                <StatusBadge status={tpl.category} size="xs" />
              </div>
              <div className="mt-3 flex flex-wrap gap-1.5">
                {tpl.schema_fields.map((f) => (
                  <span key={f} className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[11px] text-slate-700">
                    {`{{${f}}}`}
                  </span>
                ))}
              </div>
              <div className="mt-3 max-h-24 overflow-hidden rounded-lg border border-slate-200 bg-slate-50 p-2.5 font-mono text-[11px] text-slate-500">
                {tpl.body_html}
              </div>
            </div>
            <button onClick={() => openGenerator(tpl)} className="omni-btn-primary w-full text-xs">
              <Sparkles className="h-3.5 w-3.5" /> Generate Branded PDF
            </button>
          </div>
        ))}
      </div>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create Document Template" size="lg">
        <form onSubmit={createTemplate} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="omni-label">Template Name</label><input required className="omni-input" value={newTpl.name} onChange={(e) => setNewTpl({ ...newTpl, name: e.target.value })} /></div>
            <div><label className="omni-label">Category</label>
              <select className="omni-input" value={newTpl.category} onChange={(e) => setNewTpl({ ...newTpl, category: e.target.value })}>
                <option value="NOTARY">Notary</option>
                <option value="LEGAL">Legal</option>
              </select>
            </div>
          </div>
          <div><label className="omni-label">Schema Field Keys (comma separated)</label><input className="omni-input font-mono" value={newTpl.schema_fields} onChange={(e) => setNewTpl({ ...newTpl, schema_fields: e.target.value })} /></div>
          <div><label className="omni-label">HTML Body</label><textarea rows={6} className="omni-input font-mono text-xs" value={newTpl.body_html} onChange={(e) => setNewTpl({ ...newTpl, body_html: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setCreateOpen(false)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">Save Template</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(genTemplate)} onClose={() => setGenTemplate(null)} title={`Generate PDF: ${genTemplate?.name || ""}`} size="lg">
        <form onSubmit={generatePdf} className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-2">
            <div><label className="omni-label">Output Document Title</label><input required className="omni-input" value={genTitle} onChange={(e) => setGenTitle(e.target.value)} /></div>
            <div><label className="omni-label">Link to Client (Optional)</label>
              <select className="omni-input" value={genClient} onChange={(e) => setGenClient(e.target.value)}>
                <option value="">— None —</option>
                {clients.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
              </select>
            </div>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {genTemplate?.schema_fields.map((field) => (
              <div key={field}>
                <label className="omni-label">{field.replace(/_/g, " ")}</label>
                <input
                  required
                  className="omni-input"
                  value={genValues[field] || ""}
                  onChange={(e) => setGenValues({ ...genValues, [field]: e.target.value })}
                />
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setGenTemplate(null)} className="omni-btn-secondary">Cancel</button>
            <button type="submit" className="omni-btn-primary">
              <Download className="h-4 w-4" /> Generate &amp; Download PDF
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
