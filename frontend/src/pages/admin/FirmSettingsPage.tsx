import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";
import { useToast } from "../../components/Toast";
import { Tenant } from "../../types";

export function FirmSettingsPage() {
  const { user, refreshUser } = useAuth();
  const { notify } = useToast();
  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!user?.tenant) return;
    api.get(`/tenants/${user.tenant}/`).then((res) => setTenant(res.data)).catch(() => {});
  }, [user]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tenant) return;
    setSaving(true);
    try {
      await api.patch(`/tenants/${tenant.id}/`, {
        name: tenant.name,
        tax_rate: tenant.tax_rate,
        contact_email: tenant.contact_email,
        phone: tenant.phone,
        tagline: tenant.tagline,
        jurisdiction_config: tenant.jurisdiction_config,
      });
      await refreshUser();
      notify("Firm compliance & jurisdiction settings saved!", "success");
    } catch (err) {
      notify(extractApiError(err), "error");
    } finally {
      setSaving(false);
    }
  };

  if (!tenant) return <div className="py-12 text-center text-sm text-slate-500">Loading settings...</div>;

  return (
    <div className="max-w-3xl space-y-6">
      <div>
        <h1 className="text-2xl font-extrabold text-omni-navy">Firm Settings &amp; Jurisdiction Config</h1>
        <p className="text-sm text-slate-500">Configure tax rate, remote notarization rules, retention years, and disclaimers.</p>
      </div>

      <form onSubmit={handleSave} className="omni-card space-y-5 p-6">
        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="omni-label">Organization Name</label>
            <input className="omni-input" value={tenant.name} onChange={(e) => setTenant({ ...tenant, name: e.target.value })} />
          </div>
          <div>
            <label className="omni-label">Tax Rate (e.g. 0.0800 = 8%)</label>
            <input className="omni-input" value={tenant.tax_rate} onChange={(e) => setTenant({ ...tenant, tax_rate: e.target.value })} />
          </div>
          <div>
            <label className="omni-label">Contact Email</label>
            <input className="omni-input" value={tenant.contact_email} onChange={(e) => setTenant({ ...tenant, contact_email: e.target.value })} />
          </div>
          <div>
            <label className="omni-label">Phone</label>
            <input className="omni-input" value={tenant.phone} onChange={(e) => setTenant({ ...tenant, phone: e.target.value })} />
          </div>
        </div>

        <div>
          <label className="omni-label">Public Portal Tagline</label>
          <input className="omni-input" value={tenant.tagline} onChange={(e) => setTenant({ ...tenant, tagline: e.target.value })} />
        </div>

        <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-omni-navy">Jurisdiction Compliance Policy</h3>
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label className="omni-label">Retention Period (Years)</label>
              <input
                type="number"
                className="omni-input"
                value={tenant.jurisdiction_config?.retention_years ?? 7}
                onChange={(e) =>
                  setTenant({
                    ...tenant,
                    jurisdiction_config: {
                      ...tenant.jurisdiction_config,
                      retention_years: Number(e.target.value),
                    },
                  })
                }
              />
            </div>
            <div className="flex flex-col justify-center gap-2 text-xs font-medium text-slate-700">
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={Boolean(tenant.jurisdiction_config?.allow_remote_notarization)}
                  onChange={(e) =>
                    setTenant({
                      ...tenant,
                      jurisdiction_config: {
                        ...tenant.jurisdiction_config,
                        allow_remote_notarization: e.target.checked,
                      },
                    })
                  }
                />
                Allow Remote (Simulated Demo) Notarization
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="checkbox"
                  checked={Boolean(tenant.jurisdiction_config?.require_witness)}
                  onChange={(e) =>
                    setTenant({
                      ...tenant,
                      jurisdiction_config: {
                        ...tenant.jurisdiction_config,
                        require_witness: e.target.checked,
                      },
                    })
                  }
                />
                Require Independent Witness
              </label>
            </div>
          </div>
          <div>
            <label className="omni-label">Legal Disclaimer</label>
            <input
              className="omni-input"
              value={tenant.jurisdiction_config?.legal_disclaimer || ""}
              onChange={(e) =>
                setTenant({
                  ...tenant,
                  jurisdiction_config: { ...tenant.jurisdiction_config, legal_disclaimer: e.target.value },
                })
              }
            />
          </div>
        </div>

        <div className="flex justify-end">
          <button type="submit" disabled={saving} className="omni-btn-primary">
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Configuration"}
          </button>
        </div>
      </form>
    </div>
  );
}
