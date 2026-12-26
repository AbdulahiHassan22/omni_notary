# OmniNotary & Legal Services

**OmniTeckno / OMNIOS LLC — Full-Stack Development Challenge (Challenge 17)**

> **Compliance Notice:** *SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED.* All e-signatures, KYC identity verifications, SMS/email alerts, and payments in this application are simulated for technical evaluation. Never store real national IDs or payment card numbers. This application has not passed a complete security review and must not be used for real client or legal data.

---

## 1. Architecture & Brand Identity

**OmniNotary & Legal Services** is a secure, multi-tenant web platform built for notary offices, law firms, corporate legal departments, and their clients.

### Tech Stack
| Layer | Technology |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons, Axios |
| **Backend** | Python 3.12, Django 5, Django REST Framework, SimpleJWT, `drf-spectacular` (OpenAPI/Swagger), `django-filter` |
| **PDF Engine** | ReportLab (branded OmniTeckno PDFs generated from `{{variable}}` templates) |
| **Database** | PostgreSQL 15+ (UUID PKs, indexes, uniqueness constraints; optional SQLite fallback for isolated local testing) |
| **Deployment** | Gunicorn WSGI, Nginx reverse proxy, Docker Compose, systemd unit, `pg_dump` / `pg_restore` script |

### OmniTeckno / OmniOS Branding Tokens
Consistent across Login, Sidebar, Header, Public Service Directory, Dashboards, and Generated PDFs:
- **Deep Navy:** `#0F172A` (`--omni-navy`)
- **Slate:** `#1E293B` (`--omni-slate`)
- **Primary Accent Blue:** `#2563EB` (`--omni-blue`)
- **Telemetry Cyan Highlight:** `#06B6D4` (`--omni-cyan`)
- **Surface / Canvas:** `#FFFFFF` / `#F8FAFC`
- **Typography:** Inter (UI) & JetBrains Mono (sequence numbers, SHA-256 hashes, audit IDs)

---

## 2. Repository Structure

```text
omni_notary/
├── backend/
│   ├── config/              # settings.py, urls.py, wsgi.py, permissions.py, middleware.py, exceptions.py, viewsets.py
│   ├── apps/
│   │   ├── tenancy/         # Tenant, Office, User, AuditEvent + seed_data command
│   │   ├── clients/         # Client, ClientConsent, IdentityCheck
│   │   ├── notary/          # Service, Appointment, NotarialAct, NotaryJournalEntry
│   │   ├── legal/           # LegalMatter, MatterParty, ConflictCheck, MatterTask, Deadline
│   │   ├── documents/       # Template, Document, DocumentVersion, Approval, SignatureRecord + PDF engine
│   │   ├── billing/         # Invoice, InvoiceLine, Payment
│   │   ├── communications/  # Message, Notification
│   │   └── reports/         # KPI analytics & CSV exports
│   ├── tests/               # Automated security & workflow test suite
│   ├── requirements.txt
│   └── manage.py
├── frontend/
│   └── src/
│       ├── api/             # Axios client with JWT refresh interceptors & protected blob downloads
│       ├── auth/            # AuthContext, ProtectedRoute, RoleGuard
│       ├── components/      # OmniLogo, ComplianceBanner, Layout, DataTable, StatusBadge, Modal, FileUploader, Toast
│       └── pages/
│           ├── public/      # LoginPage, PublicServiceDirectory (/public/:tenantSlug)
│           ├── admin/       # PlatformAdminDashboard, FirmAdminDashboard, AuditLogsPage, FirmSettingsPage
│           ├── notary/      # NotaryWorkbench (Appointments, ID Queue, Act Runner, Immutable Journal)
│           ├── lawyer/      # LawyerWorkbench, MatterDetailPage (Conflicts, Tasks, Deadlines, Docs, Messages)
│           ├── client/      # ClientPortal (Bookings, Matters, Downloads, Invoices+SimPay, Messages)
│           └── shared/      # ClientsPage, CalendarPage, TemplateEditorPage, ReportsPage
├── deploy/
│   ├── nginx.conf
│   ├── gunicorn.service
│   ├── docker-compose.yml
│   ├── Dockerfile.backend
│   ├── Dockerfile.frontend
│   └── backup_restore.sh
├── .env.example
└── README.md
```

---

## 3. Implemented Workflow Controls and Limitations

1. **Tenant Scoping:**
   - Every tenant-scoped model carries a `tenant` ForeignKey.
   - `TenantScopedViewSet` filters its querysets by `request.user.tenant` and injects `tenant` on create. Individual actions and related-object writes also need explicit checks; the full application has not yet been comprehensively audited.
2. **Platform Administrator Privacy Rule:**
   - `PLATFORM_ADMIN` manages firms (`Tenant`), plans, jurisdiction settings, and system audit logs, **and is strictly blocked (`403 PermissionDenied`)** from private client profiles, identity documents, legal matters, documents, and messages.
3. **RBAC & Object-Level Permissions:**
   - Roles: `PLATFORM_ADMIN`, `FIRM_ADMIN`, `NOTARY`, `LAWYER`, `RECEPTIONIST`, `CLIENT`.
   - `CLIENT` users only see records linked to their own `Client` profile.
   - Confidential `LegalMatter` records (`is_confidential=True`) are accessible **only** to `responsible_lawyer`, explicitly added `assigned_staff`, and `FIRM_ADMIN`.
   - Navigation, routes, and API endpoints are role-scoped. Receptionists can handle appointment intake but cannot view identity checks, notarial acts, or journal entries; only notaries can create and complete acts. Firm-wide reports and exports are restricted to `FIRM_ADMIN`.
4. **Audit Events & Versioning:**
   - Selected logins, workflow transitions, downloads, approvals, and financial transactions emit an `AuditEvent`. Audit coverage and database-level immutability are not complete.
   - Document uploads append incremented `DocumentVersion` records with SHA-256 checksums.
   - Journal entries cannot be modified or deleted through the journal API (`403 Forbidden` on `PUT`/`PATCH`/`DELETE`); corrections append a new entry linked via `previous_entry`. This is not a database-level append-only guarantee.
5. **Service-Layer Transaction Gates (`transaction.atomic()`):**
   - **Appointment Confirmation:** Rejects overlapping `CONFIRMED` bookings for the same staff/office slot (`400 VALIDATION_ERROR`).
   - **Notarial Act Completion:** Enforces Gate 1 (`NOTARY` role & same tenant), Gate 2 (approved non-expired `IdentityCheck`), Gate 3 (attached `DocumentVersion`), then atomically generates sequential `NJ-YYYY-XXXX` journal entry, simulated `DEMO_NOTARY_SEAL`, and marks the appointment `COMPLETED`.
   - **Legal Matter Lifecycle:** Blocks `CONFLICT_CHECK -> ACTIVE` without a `CLEAR`/`WAIVED` `ConflictCheck`; blocks `-> CLOSED` if any `MatterTask` is not `DONE` or any `Approval` is `PENDING`.
   - **Billing Integrity:** Auto-calculates `subtotal`, `tax_amount`, and `total_amount` from `tenant.tax_rate`; simulated payments automatically transition invoice status to `PARTIALLY_PAID` / `PAID` / `REFUNDED`.

### Known gaps against the challenge

- The assessment is **not complete**. Several screens and endpoints still need a full end-to-end permissions, validation, and usability review, especially nested legal tasks/deadlines, client profiles, templates, and administrative actions. Existing tests do not establish complete tenant or object isolation.
- Password reset only records a simulated request; invitations, actual email/SMS delivery, scheduled reminders, and real payment or identity integrations are not implemented. Logout does not guarantee server-side token revocation.
- Public requests, identity evidence, document drafting/review, calendar availability and client uploads do not yet cover every requested end-to-end scenario. Upload checks currently enforce size and filename extension, not file-content verification or malware scanning.
- Notary and appointment locking uses database row locks where supported; concurrent booking and journal sequencing have not been verified against PostgreSQL. SQLite does not provide equivalent row locking. The audit trail and journal are not protected against direct database changes.
- Production hardening remains incomplete, including comprehensive authorization, rate limiting, secure secret/host configuration, private file storage and backup verification. Do not deploy this prototype for real users or confidential data. The deployment files below are assessment starting points, not proof of a running secure deployment.
- Screenshots, a 5–10 minute demo recording, and deployment evidence required by the submission are not provided.

Identity evidence and document versions are served through authenticated API endpoints rather than public `/media/` URLs. The evidence endpoint is `GET /api/v1/identity-checks/{id}/evidence/`.

---

## 4. Demo Accounts (Seeded by `python manage.py seed_data`)

All accounts share password: **`DemoPass123!`**

| Role | Email | Tenant | Primary View |
| :--- | :--- | :--- | :--- |
| Platform Admin | `platform@omniteckno.com` | Global | `/platform-admin` |
| Firm Admin | `admin@lexguard.demo` | LexGuard Legal & Notary | `/firm-admin` |
| Notary | `notary@lexguard.demo` | LexGuard Legal & Notary | `/notary` |
| Lawyer | `lawyer@lexguard.demo` | LexGuard Legal & Notary | `/lawyer` |
| Receptionist | `reception@lexguard.demo` | LexGuard Legal & Notary | `/notary` |
| Client | `client@lexguard.demo` | LexGuard Legal & Notary | `/client` |
| Tenant B Admin | `admin@aegis.demo` | Aegis Corporate Law | `/firm-admin` |

Public Booking URLs: `/public/lexguard` and `/public/aegis`.

---

## 5. Local Development Setup

### Option A — With PostgreSQL (Recommended)
```bash
cp .env.example .env
# Edit .env with your PostgreSQL credentials (USE_SQLITE=false)

cd backend
python -m venv venv
# Windows: venv\Scripts\activate  |  Linux/macOS: source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver 127.0.0.1:8002
```

### Option B — Quick Local Run (SQLite Fallback)
```bash
cd backend
# PowerShell: $env:USE_SQLITE="true"
# Bash: export USE_SQLITE=true
python manage.py migrate
python manage.py seed_data
python manage.py runserver 127.0.0.1:8002
```

### Frontend
```bash
cd frontend
npm install
npm run dev
# Opens http://127.0.0.1:5175 (proxied to http://127.0.0.1:8002/api)
```

### OpenAPI / Swagger Documentation
- Swagger UI: `http://localhost:8002/api/docs/`
- ReDoc: `http://localhost:8002/api/redoc/`
- Raw OpenAPI Schema: `http://localhost:8002/api/schema/`

---

## 6. Running Automated Tests

```bash
cd backend
# With SQLite for isolated CI/test run:
USE_SQLITE=true python manage.py test tests --verbosity=2
```
On Windows PowerShell, use `$env:USE_SQLITE="true"; python manage.py test tests --verbosity=2`.
The 17 tests cover, among other cases:
1. Cross-tenant isolation, `PLATFORM_ADMIN` privacy block, and confidential matter scoping.
2. Appointment double-booking prevention.
3. Notarial act 3-gate completion workflow and sequential journal generation.
4. Immutable `NotaryJournalEntry` (`403` on PATCH/PUT/DELETE) and corrective entry linking.
5. Legal matter `CONFLICT_CHECK -> ACTIVE` and `-> CLOSED` transition gates.
6. Invoice auto-calculation (subtotal, discount, tax, total) and simulated payment transitions.
7. Template placeholder rendering and ReportLab branded PDF generation.

---

## 7. Deployment Starting Point (Linux VPS + Nginx + Gunicorn + PostgreSQL)

These steps are for an isolated assessment environment only, not a production security certification.

### Docker Compose (Fastest)
```bash
cp .env.example .env
# Update DJANGO_SECRET_KEY, DB_PASSWORD, DJANGO_ALLOWED_HOSTS, CORS_ALLOWED_ORIGINS
docker compose -f deploy/docker-compose.yml up --build -d
```

### Manual Ubuntu/Debian VPS Deployment
1. Install packages: `sudo apt install python3-venv postgresql nginx certbot python3-certbot-nginx`
2. Create PostgreSQL database and user matching `.env`.
3. Clone repository to `/var/www/omninotary`, install backend venv requirements, run `migrate`, `collectstatic`, and `seed_data`.
4. Build frontend: `cd frontend && npm ci && npm run build`.
5. Install systemd service:
   ```bash
   sudo mkdir -p /var/log/omninotary && sudo chown www-data:www-data /var/log/omninotary
   sudo cp deploy/gunicorn.service /etc/systemd/system/omninotary.service
   sudo systemctl daemon-reload && sudo systemctl enable --now omninotary
   ```
6. Install Nginx config & enable HTTPS:
   ```bash
   sudo cp deploy/nginx.conf /etc/nginx/sites-available/omninotary
   sudo ln -s /etc/nginx/sites-available/omninotary /etc/nginx/sites-enabled/
   sudo nginx -t && sudo systemctl reload nginx
   sudo certbot --nginx -d omninotary.yourdomain.com
   ```

### Ubuntu app2 assessment deployment (ports 8002/9002)

The `omninotary-app2` branch contains a locally built frontend. Clone it to a
separate directory, then run:

```bash
sudo git clone --branch omninotary-app2 https://github.com/AbdulahiHassan22/omni_notary.git /opt/app2
cd /opt/app2
APP2_HOST=13.61.23.180 bash deploy.sh
```

The script uses `db2`, `app2.service`, `/var/www/app2`, and Nginx port 8002;
it does not configure app1. It refuses to overwrite unmanaged app2 files or an
existing unmanaged `db2`. If PostgreSQL role `appuser` already exists, provide
its existing password interactively or via `APP2_DB_PASSWORD`; its password is
never reset. On reruns the root-owned, mode-600 `/opt/app2/.env` retains the
generated credentials. Existing `/swapfile` files are left untouched.

Open `http://13.61.23.180:8002/` after allowing TCP port 8002 in the EC2
security group and host firewall. This is **unencrypted HTTP**; passwords,
tokens and other data can be intercepted. Admin cookies are deliberately
non-secure for this HTTP-only assessment. Use HTTPS and secure cookies before
handling anything sensitive; the prototype itself is not approved for real
client or legal data.

The seed command creates a superuser with a publicly known password and is
therefore skipped by default. To explicitly seed a disposable, isolated demo,
run `APP2_HOST=13.61.23.180 APP2_SEED_DEMO=1 bash deploy.sh`; never expose
those demo accounts publicly. Uploaded documents remain behind authenticated
API endpoints, not publicly served from `/media/`.

### Database Backup & Restore
```bash
chmod +x deploy/backup_restore.sh
# Backup
DB_NAME=omninotary DB_USER=omninotary ./deploy/backup_restore.sh backup backup_2026.dump
# Restore
DB_NAME=omninotary DB_USER=omninotary ./deploy/backup_restore.sh restore backup_2026.dump
```
