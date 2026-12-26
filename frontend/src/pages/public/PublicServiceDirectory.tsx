import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowLeft, Calendar, CheckCircle2, Clock, MapPin, ShieldCheck } from "lucide-react";
import { api, extractApiError } from "../../api/client";
import { ComplianceBanner } from "../../components/ComplianceBanner";
import { Modal } from "../../components/Modal";
import { OmniLogo } from "../../components/OmniLogo";
import { useToast } from "../../components/Toast";
import { Office, Service, Tenant } from "../../types";

export function PublicServiceDirectory() {
  const { tenantSlug = "lexguard" } = useParams();
  const { notify } = useToast();

  const [tenant, setTenant] = useState<Tenant | null>(null);
  const [offices, setOffices] = useState<Office[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedService, setSelectedService] = useState<Service | null>(null);
  const [confirmationRef, setConfirmationRef] = useState<string | null>(null);

  const [form, setForm] = useState({
    office: "",
    mode: "IN_PERSON",
    scheduled_start: "",
    full_name: "",
    email: "",
    phone: "",
    client_type: "INDIVIDUAL",
    business_name: "",
    notes: "",
  });

  useEffect(() => {
    setLoading(true);
    api
      .get(`/public/tenants/${tenantSlug}/`)
      .then((res) => {
        setTenant(res.data.tenant);
        setOffices(res.data.offices || []);
        setServices(res.data.services || []);
        if (res.data.offices?.[0]) {
          setForm((f) => ({ ...f, office: res.data.offices[0].id }));
        }
      })
      .catch((err) => notify(extractApiError(err, "Firm not found."), "error"))
      .finally(() => setLoading(false));
  }, [tenantSlug, notify]);

  const submitBooking = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedService) return;
    try {
      const res = await api.post("/public/bookings/", {
        tenant_slug: tenantSlug,
        service: selectedService.id,
        ...form,
        scheduled_start: new Date(form.scheduled_start).toISOString(),
      });
      setConfirmationRef(res.data.reference_code);
      setSelectedService(null);
      notify("Appointment request submitted!", "success");
    } catch (err) {
      notify(extractApiError(err, "Could not submit booking."), "error");
    }
  };

  return (
    <div className="min-h-screen bg-omni-bg">
      <ComplianceBanner />
      <header className="bg-omni-navy text-white">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <OmniLogo variant="light" subtitle={tenant?.name || "Public Service Directory"} />
          <Link to="/login" className="omni-btn-primary text-xs">
            <ArrowLeft className="h-3.5 w-3.5" />
            Portal Sign In
          </Link>
        </div>
        <div className="mx-auto max-w-6xl px-4 pb-10 pt-6 sm:px-6">
          <p className="text-xs font-bold uppercase tracking-widest text-omni-cyan">
            Public Service Directory &amp; Online Booking
          </p>
          <h1 className="mt-2 text-3xl font-extrabold tracking-tight">
            {tenant?.name || "Loading Firm..."}
          </h1>
          <p className="mt-2 max-w-2xl text-sm text-slate-300">{tenant?.tagline}</p>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {loading ? (
          <div className="py-12 text-center text-sm text-slate-500">Loading service catalog...</div>
        ) : !tenant ? (
          <div className="omni-card p-10 text-center">
            <p className="text-sm font-bold text-slate-800">No active firm found for "{tenantSlug}".</p>
            <Link to="/public/lexguard" className="omni-btn-primary mt-4">
              View LexGuard Legal &amp; Notary
            </Link>
          </div>
        ) : (
          <div className="space-y-8">
            {confirmationRef && (
              <div className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-emerald-900">
                <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-600" />
                <div>
                  <p className="text-sm font-bold">Booking Request Received!</p>
                  <p className="mt-0.5 text-xs">
                    Reference Code: <span className="font-mono font-bold">{confirmationRef}</span>. Our intake team
                    will verify availability and send confirmation.
                  </p>
                </div>
              </div>
            )}

            <section>
              <h2 className="mb-4 text-lg font-extrabold text-omni-navy">Notary &amp; Legal Services</h2>
              <div className="grid gap-4 md:grid-cols-2">
                {services.map((svc) => (
                  <div key={svc.id} className="omni-card flex flex-col justify-between p-5">
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <span className="rounded bg-blue-50 px-2 py-0.5 text-[10px] font-bold uppercase text-omni-blue">
                            {svc.category.replace(/_/g, " ")}
                          </span>
                          <h3 className="mt-2 text-base font-bold text-omni-navy">{svc.name}</h3>
                        </div>
                        <span className="text-lg font-extrabold text-omni-navy">${svc.base_fee}</span>
                      </div>
                      <p className="mt-2 text-xs leading-relaxed text-slate-600">{svc.description}</p>
                      <div className="mt-3 flex flex-wrap gap-3 text-xs text-slate-500">
                        <span className="inline-flex items-center gap-1">
                          <Clock className="h-3.5 w-3.5" />
                          {svc.duration_minutes} mins
                        </span>
                        {svc.requires_id_verification && (
                          <span className="inline-flex items-center gap-1 text-emerald-700">
                            <ShieldCheck className="h-3.5 w-3.5" />
                            ID Verification Required
                          </span>
                        )}
                      </div>
                    </div>
                    <button
                      onClick={() => setSelectedService(svc)}
                      className="omni-btn-primary mt-5 w-full text-xs"
                    >
                      <Calendar className="h-3.5 w-3.5" />
                      Request Appointment
                    </button>
                  </div>
                ))}
              </div>
            </section>

            <section>
              <h2 className="mb-4 text-lg font-extrabold text-omni-navy">Office Locations</h2>
              <div className="grid gap-4 md:grid-cols-3">
                {offices.map((o) => (
                  <div key={o.id} className="omni-card p-5">
                    <div className="flex items-center gap-2 text-omni-blue">
                      <MapPin className="h-4 w-4" />
                      <h3 className="text-sm font-bold text-omni-navy">{o.name}</h3>
                    </div>
                    <p className="mt-2 text-xs text-slate-600">
                      {o.address}, {o.city}
                    </p>
                    <p className="mt-1 text-xs text-slate-500">{o.phone}</p>
                  </div>
                ))}
              </div>
            </section>
          </div>
        )}
      </main>

      <Modal
        open={Boolean(selectedService)}
        onClose={() => setSelectedService(null)}
        title={`Book: ${selectedService?.name || ""}`}
        subtitle={`Fee: $${selectedService?.base_fee || "0.00"} · Simulated Assessment Booking`}
        size="lg"
      >
        <form onSubmit={submitBooking} className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className="omni-label">Office Location</label>
            <select
              required
              className="omni-input"
              value={form.office}
              onChange={(e) => setForm({ ...form, office: e.target.value })}
            >
              {offices.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.name} ({o.city})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="omni-label">Session Mode</label>
            <select
              className="omni-input"
              value={form.mode}
              onChange={(e) => setForm({ ...form, mode: e.target.value })}
            >
              <option value="IN_PERSON">In Person</option>
              {tenant?.jurisdiction_config?.allow_remote_notarization && (
                <option value="REMOTE_DEMO">Remote (Simulated Demo)</option>
              )}
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="omni-label">Preferred Date &amp; Time</label>
            <input
              type="datetime-local"
              required
              className="omni-input"
              value={form.scheduled_start}
              onChange={(e) => setForm({ ...form, scheduled_start: e.target.value })}
            />
          </div>
          <div>
            <label className="omni-label">Full Name</label>
            <input
              required
              className="omni-input"
              value={form.full_name}
              onChange={(e) => setForm({ ...form, full_name: e.target.value })}
            />
          </div>
          <div>
            <label className="omni-label">Email</label>
            <input
              type="email"
              required
              className="omni-input"
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
            />
          </div>
          <div>
            <label className="omni-label">Phone</label>
            <input
              className="omni-input"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
            />
          </div>
          <div>
            <label className="omni-label">Client Type</label>
            <select
              className="omni-input"
              value={form.client_type}
              onChange={(e) => setForm({ ...form, client_type: e.target.value })}
            >
              <option value="INDIVIDUAL">Individual</option>
              <option value="BUSINESS">Business</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="omni-label">Notes / Document Summary</label>
            <textarea
              rows={3}
              className="omni-input"
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
              placeholder="Briefly describe the document(s) requiring notarization..."
            />
          </div>
          <div className="flex justify-end gap-2 sm:col-span-2">
            <button type="button" onClick={() => setSelectedService(null)} className="omni-btn-secondary">
              Cancel
            </button>
            <button type="submit" className="omni-btn-primary">
              Submit Request
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
