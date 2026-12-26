"""
Idempotent seed command for OmniNotary & Legal Services.
Populates 2 isolated tenants (LexGuard Legal & Notary, Aegis Corporate Law),
demo accounts for every role (password: DemoPass123!), realistic synthetic records,
versioned PDFs, completed journal entries, legal matters, templates, invoices & payments.
"""
import hashlib
from datetime import timedelta
from decimal import Decimal

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.billing.models import Invoice, InvoiceLine, Payment
from apps.billing.services import recalculate_invoice
from apps.clients.models import Client, ClientConsent, IdentityCheck
from apps.communications.models import Message, Notification
from apps.documents.models import Approval, Document, DocumentVersion, SignatureRecord, Template
from apps.documents.services import build_branded_pdf_bytes, compute_sha256
from apps.legal.models import ConflictCheck, Deadline, LegalMatter, MatterParty, MatterTask
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry, Service
from apps.tenancy.models import AuditEvent, Office, Tenant, User


class Command(BaseCommand):
    help = "Seed database with realistic multi-tenant demo data for OmniNotary & Legal Services."

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        password = "DemoPass123!"

        # 1. Platform Admin (no tenant)
        platform_admin, created = User.objects.get_or_create(
            email="platform@omniteckno.com",
            defaults={
                "username": "platform@omniteckno.com",
                "first_name": "Elena",
                "last_name": "Vance",
                "role": User.Role.PLATFORM_ADMIN,
                "title": "Chief Platform Administrator",
                "phone": "+1-555-0100",
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            platform_admin.set_password(password)
            platform_admin.save()

        # 2. Tenants
        lexguard, _ = Tenant.objects.get_or_create(
            slug="lexguard",
            defaults={
                "name": "LexGuard Legal & Notary",
                "plan": Tenant.Plan.ENTERPRISE,
                "tax_rate": Decimal("0.0800"),
                "contact_email": "intake@lexguard.demo",
                "phone": "+1-555-0140",
                "website": "https://www.omniteckno.com",
                "tagline": "Zero-Trust Notarial Execution & Corporate Legal Counsel",
                "jurisdiction_config": {
                    "jurisdiction_name": "Metropolitan District (Prototype)",
                    "allow_remote_notarization": True,
                    "require_witness": False,
                    "retention_years": 10,
                    "currency": "USD",
                    "legal_disclaimer": "SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED.",
                },
            },
        )

        aegis, _ = Tenant.objects.get_or_create(
            slug="aegis",
            defaults={
                "name": "Aegis Corporate Law",
                "plan": Tenant.Plan.PROFESSIONAL,
                "tax_rate": Decimal("0.0750"),
                "contact_email": "hello@aegis.demo",
                "phone": "+1-555-0290",
                "website": "https://www.omnios.us",
                "tagline": "Enterprise Governance, M&A Advisory & Certified Filings",
                "jurisdiction_config": {
                    "jurisdiction_name": "Northern Commercial Circuit (Prototype)",
                    "allow_remote_notarization": False,
                    "require_witness": True,
                    "retention_years": 7,
                    "currency": "USD",
                    "legal_disclaimer": "SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED.",
                },
            },
        )

        # 3. Offices
        lex_hq, _ = Office.objects.get_or_create(
            tenant=lexguard,
            name="LexGuard Downtown HQ",
            defaults={
                "address": "420 Omni Plaza, Suite 1200",
                "city": "Arlington",
                "timezone": "UTC",
                "phone": "+1-555-0141",
            },
        )
        lex_north, _ = Office.objects.get_or_create(
            tenant=lexguard,
            name="LexGuard Northside Branch",
            defaults={
                "address": "880 Harbor View Blvd, Floor 4",
                "city": "Alexandria",
                "timezone": "UTC",
                "phone": "+1-555-0142",
            },
        )
        aegis_hq, _ = Office.objects.get_or_create(
            tenant=aegis,
            name="Aegis Financial District Office",
            defaults={
                "address": "1500 Meridian Tower, Floor 22",
                "city": "Boston",
                "timezone": "UTC",
                "phone": "+1-555-0291",
            },
        )

        # 4. Users helper
        def make_user(email, first, last, role, tenant, office=None, title=""):
            u, u_created = User.objects.get_or_create(
                email=email,
                defaults={
                    "username": email,
                    "first_name": first,
                    "last_name": last,
                    "role": role,
                    "tenant": tenant,
                    "office": office,
                    "title": title,
                    "phone": "+1-555-0199",
                },
            )
            if u_created:
                u.set_password(password)
                u.save()
            return u

        lex_admin = make_user("admin@lexguard.demo", "Marcus", "Sterling", User.Role.FIRM_ADMIN, lexguard, lex_hq, "Managing Partner")
        lex_notary = make_user("notary@lexguard.demo", "Clara", "Okafor", User.Role.NOTARY, lexguard, lex_hq, "Senior Commissioned Notary (Demo)")
        lex_lawyer = make_user("lawyer@lexguard.demo", "David", "Kim", User.Role.LAWYER, lexguard, lex_hq, "Lead Corporate Counsel")
        lex_reception = make_user("reception@lexguard.demo", "Sofia", "Mendes", User.Role.RECEPTIONIST, lexguard, lex_hq, "Intake Coordinator")
        lex_client_user = make_user("client@lexguard.demo", "Jordan", "Patel", User.Role.CLIENT, lexguard, None, "Client Portal User")
        aegis_admin = make_user("admin@aegis.demo", "Priya", "Nair", User.Role.FIRM_ADMIN, aegis, aegis_hq, "Aegis Managing Director")
        aegis_notary = make_user("notary@aegis.demo", "Arthur", "Hale", User.Role.NOTARY, aegis, aegis_hq, "Aegis Notary Officer")

        # 5. Services (LexGuard)
        svc_aff, _ = Service.objects.get_or_create(
            tenant=lexguard,
            name="Sworn Affidavit Notarization",
            defaults={
                "category": Service.Category.AFFIDAVIT,
                "description": "Formal verification and witnessing of sworn statements and affidavits.",
                "base_fee": Decimal("45.00"),
                "duration_minutes": 30,
                "requires_id_verification": True,
            },
        )
        svc_ack, _ = Service.objects.get_or_create(
            tenant=lexguard,
            name="Corporate Acknowledgment",
            defaults={
                "category": Service.Category.ACKNOWLEDGMENT,
                "description": "Acknowledgment of signatures on board resolutions, deeds, and commercial contracts.",
                "base_fee": Decimal("65.00"),
                "duration_minutes": 30,
                "requires_id_verification": True,
            },
        )
        svc_copy, _ = Service.objects.get_or_create(
            tenant=lexguard,
            name="Certified True Copy",
            defaults={
                "category": Service.Category.CERTIFIED_COPY,
                "description": "Inspection and certified copy attestation of original corporate or personal records.",
                "base_fee": Decimal("35.00"),
                "duration_minutes": 20,
                "requires_id_verification": True,
            },
        )
        svc_wit, _ = Service.objects.get_or_create(
            tenant=lexguard,
            name="Document Witnessing & Seal",
            defaults={
                "category": Service.Category.WITNESSING,
                "description": "Independent official witnessing and simulated tamper-evident sealing.",
                "base_fee": Decimal("55.00"),
                "duration_minutes": 45,
                "requires_id_verification": True,
            },
        )

        # Services (Aegis)
        Service.objects.get_or_create(
            tenant=aegis,
            name="Executive Share Transfer Witnessing",
            defaults={
                "category": Service.Category.WITNESSING,
                "description": "In-person witnessing for share transfer deeds and board resolutions.",
                "base_fee": Decimal("120.00"),
                "duration_minutes": 45,
                "requires_id_verification": True,
            },
        )

        # 6. Clients (LexGuard)
        client_jordan, _ = Client.objects.get_or_create(
            tenant=lexguard,
            email="client@lexguard.demo",
            defaults={
                "user": lex_client_user,
                "client_type": Client.ClientType.INDIVIDUAL,
                "full_name": "Jordan Patel",
                "phone": "+1-555-0188",
                "address": "101 Liberty Way, Apt 7B, Arlington",
                "kyc_status": Client.KYCStatus.VERIFIED,
            },
        )
        client_nova, _ = Client.objects.get_or_create(
            tenant=lexguard,
            email="legal@novasystems.demo",
            defaults={
                "client_type": Client.ClientType.BUSINESS,
                "full_name": "Hannah Brooks",
                "business_name": "Nova Systems Holdings LLC",
                "phone": "+1-555-0174",
                "address": "740 Tech Corridor, Alexandria",
                "kyc_status": Client.KYCStatus.PENDING,
            },
        )
        client_rivera, _ = Client.objects.get_or_create(
            tenant=lexguard,
            email="m.rivera@example.demo",
            defaults={
                "client_type": Client.ClientType.INDIVIDUAL,
                "full_name": "Mateo Rivera",
                "phone": "+1-555-0162",
                "address": "325 Oak Avenue, Arlington",
                "kyc_status": Client.KYCStatus.UNVERIFIED,
            },
        )

        # Client (Aegis — strictly isolated!)
        client_aegis, _ = Client.objects.get_or_create(
            tenant=aegis,
            email="cfo@meridianventures.demo",
            defaults={
                "client_type": Client.ClientType.BUSINESS,
                "full_name": "Evelyn Grant",
                "business_name": "Meridian Ventures Inc.",
                "phone": "+1-555-0299",
                "address": "900 Beacon St, Boston",
                "kyc_status": Client.KYCStatus.VERIFIED,
            },
        )

        # Consents
        ClientConsent.objects.get_or_create(
            tenant=lexguard,
            client=client_jordan,
            consent_type=ClientConsent.ConsentType.SIMULATED_ESIGN,
            defaults={"ip_address": "127.0.0.1"},
        )

        # 7. Identity Checks (Simulated/Masked)
        id_jordan, _ = IdentityCheck.objects.get_or_create(
            tenant=lexguard,
            client=client_jordan,
            document_number_masked="PASS-****-4829",
            defaults={
                "document_type": IdentityCheck.DocumentType.PASSPORT_DEMO,
                "status": IdentityCheck.Status.APPROVED,
                "reviewed_by": lex_notary,
                "reviewed_at": now - timedelta(days=5),
                "expires_at": now + timedelta(days=360),
                "is_simulated": True,
            },
        )
        IdentityCheck.objects.get_or_create(
            tenant=lexguard,
            client=client_nova,
            document_number_masked="CORP-****-9104",
            defaults={
                "document_type": IdentityCheck.DocumentType.CORPORATE_REG,
                "status": IdentityCheck.Status.PENDING,
                "is_simulated": True,
            },
        )

        # 8. Templates
        tpl_aff, _ = Template.objects.get_or_create(
            tenant=lexguard,
            name="Standard Sworn Affidavit",
            defaults={
                "category": Template.Category.NOTARY,
                "schema_fields": ["affiant_name", "jurisdiction", "statement_summary", "execution_date"],
                "body_html": (
                    "<h2>SWORN AFFIDAVIT (SIMULATED ASSESSMENT TEMPLATE)</h2>"
                    "<p>I, <strong>{{affiant_name}}</strong>, residing in {{jurisdiction}}, do solemnly affirm and declare as follows:</p>"
                    "<p>{{statement_summary}}</p>"
                    "<p>Executed on {{execution_date}} under OmniNotary & Legal Services assessment prototype rules.</p>"
                ),
            },
        )
        Template.objects.get_or_create(
            tenant=lexguard,
            name="Corporate NDA Agreement",
            defaults={
                "category": Template.Category.LEGAL,
                "schema_fields": ["disclosing_party", "receiving_party", "effective_date", "term_years"],
                "body_html": (
                    "<h2>MUTUAL NON-DISCLOSURE AGREEMENT</h2>"
                    "<p>This Agreement is entered into on {{effective_date}} between {{disclosing_party}} and {{receiving_party}}.</p>"
                    "<p>Confidential information disclosed under this prototype agreement shall remain protected for {{term_years}} years.</p>"
                ),
            },
        )

        # 9. Appointments
        appt_completed, _ = Appointment.objects.get_or_create(
            tenant=lexguard,
            reference_code="APT-LEX101",
            defaults={
                "office": lex_hq,
                "client": client_jordan,
                "service": svc_aff,
                "assigned_staff": lex_notary,
                "mode": Appointment.Mode.IN_PERSON,
                "scheduled_start": now - timedelta(days=3),
                "scheduled_end": now - timedelta(days=3) + timedelta(minutes=30),
                "status": Appointment.Status.COMPLETED,
                "notes": "Identity verified on site; original sworn affidavit executed.",
            },
        )
        appt_confirmed, _ = Appointment.objects.get_or_create(
            tenant=lexguard,
            reference_code="APT-LEX102",
            defaults={
                "office": lex_hq,
                "client": client_jordan,
                "service": svc_ack,
                "assigned_staff": lex_notary,
                "mode": Appointment.Mode.REMOTE_DEMO,
                "scheduled_start": now + timedelta(days=1, hours=2),
                "scheduled_end": now + timedelta(days=1, hours=2, minutes=30),
                "status": Appointment.Status.CONFIRMED,
                "notes": "Ready for remote demo acknowledgment session.",
            },
        )
        appt_pending, _ = Appointment.objects.get_or_create(
            tenant=lexguard,
            reference_code="APT-LEX103",
            defaults={
                "office": lex_north,
                "client": client_nova,
                "service": svc_wit,
                "assigned_staff": lex_notary,
                "mode": Appointment.Mode.IN_PERSON,
                "scheduled_start": now + timedelta(days=2, hours=4),
                "scheduled_end": now + timedelta(days=2, hours=4, minutes=45),
                "status": Appointment.Status.REQUESTED,
                "notes": "Awaiting corporate ID approval before confirmation.",
            },
        )

        # 10. Legal Matters
        matter_active, _ = LegalMatter.objects.get_or_create(
            tenant=lexguard,
            matter_number="MAT-2026-0001",
            defaults={
                "title": "Patel Residential Property Closing",
                "category": "Real Estate",
                "client": client_jordan,
                "responsible_lawyer": lex_lawyer,
                "status": LegalMatter.Status.ACTIVE,
                "is_confidential": False,
                "description": "Closing package review, title acknowledgment, and escrow compliance checklist.",
            },
        )
        matter_conf, _ = LegalMatter.objects.get_or_create(
            tenant=lexguard,
            matter_number="MAT-2026-0002",
            defaults={
                "title": "Nova Systems Series-A Governance Audit",
                "category": "Corporate / M&A",
                "client": client_nova,
                "responsible_lawyer": lex_lawyer,
                "status": LegalMatter.Status.CONFLICT_CHECK,
                "is_confidential": True,
                "description": "Restricted board governance review prior to institutional financing.",
            },
        )
        matter_conf.assigned_staff.add(lex_lawyer)

        # Aegis isolated matter
        LegalMatter.objects.get_or_create(
            tenant=aegis,
            matter_number="MAT-2026-0001",
            defaults={
                "title": "Meridian Cross-Border Licensing Deal",
                "category": "Commercial",
                "client": client_aegis,
                "responsible_lawyer": aegis_admin,
                "status": LegalMatter.Status.ACTIVE,
                "is_confidential": True,
                "description": "Aegis tenant confidential transaction — invisible to LexGuard and Platform Admin.",
            },
        )

        MatterParty.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            name="Harbor Title Escrow LLC",
            defaults={"role_in_matter": MatterParty.PartyRole.CO_COUNSEL, "contact_info": "closing@harbortitle.demo"},
        )
        ConflictCheck.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            searched_query="Jordan Patel",
            defaults={
                "matches_found": [],
                "resolution": ConflictCheck.Resolution.CLEAR,
                "resolved_by": lex_lawyer,
                "resolved_at": now - timedelta(days=10),
                "notes": "No opposing party conflicts detected in LexGuard database.",
            },
        )

        MatterTask.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            title="Verify Closing Disclosure Figures",
            defaults={
                "description": "Cross-check escrow fee table against signed acknowledgment draft.",
                "assigned_to": lex_lawyer,
                "priority": MatterTask.Priority.HIGH,
                "status": MatterTask.Status.IN_PROGRESS,
                "due_date": (now + timedelta(days=3)).date(),
                "requires_review": True,
            },
        )
        MatterTask.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            title="Archive Signed Deed Copy",
            defaults={
                "description": "Store final notarized PDF in client download vault.",
                "assigned_to": lex_reception,
                "priority": MatterTask.Priority.MEDIUM,
                "status": MatterTask.Status.TODO,
                "due_date": (now - timedelta(days=1)).date(),  # Overdue demo task
                "requires_review": False,
            },
        )
        MatterTask.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            title="Collect Client e-Sign Consent",
            defaults={
                "description": "Ensure simulated e-Sign disclosure acceptance is logged.",
                "assigned_to": lex_lawyer,
                "priority": MatterTask.Priority.LOW,
                "status": MatterTask.Status.DONE,
                "due_date": (now - timedelta(days=5)).date(),
            },
        )

        Deadline.objects.get_or_create(
            tenant=lexguard,
            matter=matter_active,
            title="Final Escrow Recording Deadline",
            defaults={"due_at": now + timedelta(days=5)},
        )

        # 11. Documents + Versioned PDFs
        doc_aff, doc_created = Document.objects.get_or_create(
            tenant=lexguard,
            title="Patel Sworn Affidavit (Executed)",
            defaults={
                "category": Document.Category.NOTARY,
                "client": client_jordan,
                "matter": matter_active,
                "appointment": appt_completed,
                "tags": ["affidavit", "sealed-demo"],
                "uploaded_by": lex_notary,
            },
        )
        if doc_created or not doc_aff.versions.exists():
            pdf_v1 = build_branded_pdf_bytes(
                title="Patel Sworn Affidavit — Draft v1",
                tenant_name=lexguard.name,
                body_html="Initial draft of sworn residency affidavit for Jordan Patel.",
                metadata={"Reference": "APT-LEX101", "Status": "Draft"},
            )
            DocumentVersion.objects.create(
                tenant=lexguard,
                document=doc_aff,
                version_number=1,
                file=ContentFile(pdf_v1, name="patel_affidavit_v1.pdf"),
                original_filename="patel_affidavit_v1.pdf",
                content_type="application/pdf",
                file_size=len(pdf_v1),
                checksum_sha256=compute_sha256(pdf_v1),
                created_by=lex_reception,
                change_note="Initial draft uploaded during intake",
            )
            pdf_v2 = build_branded_pdf_bytes(
                title="Patel Sworn Affidavit — Executed v2",
                tenant_name=lexguard.name,
                body_html=(
                    "I, Jordan Patel, residing in Arlington, affirm under simulated assessment rules "
                    "that the closing documents reviewed under MAT-2026-0001 are true and accurate."
                ),
                metadata={
                    "Reference": "APT-LEX101",
                    "Journal Entry": "NJ-2026-0001",
                    "Seal": "DEMO_NOTARY_SEAL (Simulated)",
                },
            )
            dv2 = DocumentVersion.objects.create(
                tenant=lexguard,
                document=doc_aff,
                version_number=2,
                file=ContentFile(pdf_v2, name="patel_affidavit_v2_sealed.pdf"),
                original_filename="patel_affidavit_v2_sealed.pdf",
                content_type="application/pdf",
                file_size=len(pdf_v2),
                checksum_sha256=compute_sha256(pdf_v2),
                created_by=lex_notary,
                change_note="Final notarized copy with simulated seal",
            )
            SignatureRecord.objects.create(
                tenant=lexguard,
                document_version=dv2,
                signer_name=lex_notary.full_name,
                signer_role="NOTARY (SIMULATED SEAL)",
                signature_type=SignatureRecord.SignatureType.DEMO_NOTARY_SEAL,
                verification_hash=hashlib.sha256(dv2.checksum_sha256.encode()).hexdigest(),
                is_simulated=True,
            )
            Approval.objects.create(
                tenant=lexguard,
                document=doc_aff,
                matter=matter_active,
                requested_by=lex_notary,
                approver=lex_lawyer,
                status=Approval.Status.APPROVED,
                comments="Approved for client vault release.",
                decided_at=now - timedelta(days=2),
            )

        # Attach a draft doc to appt_confirmed so Notary can test completing it right away!
        doc_ack, ack_created = Document.objects.get_or_create(
            tenant=lexguard,
            title="Board Acknowledgment Certificate (Ready to Seal)",
            defaults={
                "category": Document.Category.NOTARY,
                "client": client_jordan,
                "appointment": appt_confirmed,
                "tags": ["acknowledgment", "ready"],
                "uploaded_by": lex_reception,
            },
        )
        if ack_created or not doc_ack.versions.exists():
            pdf_ack = build_branded_pdf_bytes(
                title="Corporate Acknowledgment Certificate",
                tenant_name=lexguard.name,
                body_html="Certificate of acknowledgment prepared for Jordan Patel under appointment APT-LEX102.",
                metadata={"Reference": "APT-LEX102", "Status": "Pending Simulated Seal"},
            )
            DocumentVersion.objects.create(
                tenant=lexguard,
                document=doc_ack,
                version_number=1,
                file=ContentFile(pdf_ack, name="acknowledgment_apt_lex102_v1.pdf"),
                original_filename="acknowledgment_apt_lex102_v1.pdf",
                content_type="application/pdf",
                file_size=len(pdf_ack),
                checksum_sha256=compute_sha256(pdf_ack),
                created_by=lex_reception,
                change_note="Prepared prior to remote demo session",
            )

        # 12. Notarial Acts & Immutable Journal
        act_completed, _ = NotarialAct.objects.get_or_create(
            tenant=lexguard,
            appointment=appt_completed,
            defaults={
                "notary": lex_notary,
                "client": client_jordan,
                "service": svc_aff,
                "act_type": "AFFIDAVIT",
                "participants": ["Jordan Patel"],
                "location_text": "LexGuard Downtown HQ — Room 3",
                "status": NotarialAct.Status.COMPLETED,
                "outcome_notes": "Affiant presented masked passport PASS-****-4829. Seal simulated.",
                "completed_at": now - timedelta(days=3),
            },
        )
        NotaryJournalEntry.objects.get_or_create(
            tenant=lexguard,
            sequence_number="NJ-2026-0001",
            defaults={
                "notarial_act": act_completed,
                "notary_name": lex_notary.full_name,
                "client_name": client_jordan.full_name,
                "act_type": "AFFIDAVIT",
                "id_check_reference": f"{id_jordan.document_type}:{id_jordan.document_number_masked}",
                "evidence_document_ids": [str(doc_aff.id)],
                "fee_charged": svc_aff.base_fee,
                "seal_hash": hashlib.sha256(b"NJ-2026-0001|lexguard|seed").hexdigest(),
            },
        )

        # Ready Act for interactive Notary demonstration
        NotarialAct.objects.get_or_create(
            tenant=lexguard,
            appointment=appt_confirmed,
            defaults={
                "notary": lex_notary,
                "client": client_jordan,
                "service": svc_ack,
                "act_type": "ACKNOWLEDGMENT",
                "participants": ["Jordan Patel"],
                "location_text": "Remote Demo Session (Simulated)",
                "status": NotarialAct.Status.READY,
                "outcome_notes": "ID approved and PDF attached. Ready for one-click Complete & Seal.",
            },
        )

        # 13. Invoices & Simulated Payments
        inv_paid, inv1_created = Invoice.objects.get_or_create(
            tenant=lexguard,
            invoice_number="INV-2026-0001",
            defaults={
                "client": client_jordan,
                "appointment": appt_completed,
                "status": Invoice.Status.PAID,
                "discount_amount": Decimal("0.00"),
                "due_date": (now - timedelta(days=1)).date(),
                "notes": "Sworn Affidavit execution fee.",
            },
        )
        if inv1_created:
            InvoiceLine.objects.create(
                invoice=inv_paid, description="Sworn Affidavit Notarization", quantity=1, unit_price=Decimal("45.00")
            )
            recalculate_invoice(inv_paid)
            Payment.objects.create(
                tenant=lexguard,
                invoice=inv_paid,
                amount=inv_paid.total_amount,
                method=Payment.Method.SIMULATED_CARD,
                reference_code="SIM-SEED-1001",
                is_simulated=True,
                notes="Seeded simulated card settlement",
            )

        inv_open, inv2_created = Invoice.objects.get_or_create(
            tenant=lexguard,
            invoice_number="INV-2026-0002",
            defaults={
                "client": client_jordan,
                "matter": matter_active,
                "appointment": appt_confirmed,
                "status": Invoice.Status.ISSUED,
                "discount_amount": Decimal("10.00"),
                "due_date": (now + timedelta(days=10)).date(),
                "notes": "Closing package review & upcoming acknowledgment fee.",
            },
        )
        if inv2_created:
            InvoiceLine.objects.create(
                invoice=inv_open, description="Corporate Acknowledgment", quantity=1, unit_price=Decimal("65.00")
            )
            InvoiceLine.objects.create(
                invoice=inv_open, description="Closing Document Legal Review", quantity=2, unit_price=Decimal("125.00")
            )
            recalculate_invoice(inv_open)

        # 14. Messages & Notifications
        if not Message.objects.filter(tenant=lexguard, client=client_jordan).exists():
            Message.objects.create(
                tenant=lexguard,
                client=client_jordan,
                matter=matter_active,
                sender=lex_lawyer,
                body="Welcome Jordan — your property closing matter MAT-2026-0001 passed conflict check and is active.",
                is_internal_note=False,
            )
            Message.objects.create(
                tenant=lexguard,
                client=client_jordan,
                matter=matter_active,
                sender=lex_client_user,
                body="Thank you! I see the executed affidavit in my downloads vault and my appointment tomorrow.",
                is_internal_note=False,
            )
            Message.objects.create(
                tenant=lexguard,
                client=client_jordan,
                matter=matter_active,
                sender=lex_lawyer,
                body="Internal note: Double-check escrow wire instructions before closing day.",
                is_internal_note=True,
            )

        if not Notification.objects.filter(tenant=lexguard, recipient=lex_client_user).exists():
            Notification.objects.create(
                tenant=lexguard,
                recipient=lex_client_user,
                title="Appointment Confirmed",
                body="Your Corporate Acknowledgment (APT-LEX102) is confirmed with Clara Okafor.",
                link="/client",
            )
            Notification.objects.create(
                tenant=lexguard,
                recipient=lex_client_user,
                title="Executed PDF Available",
                body="Patel Sworn Affidavit (v2, simulated seal) is ready for download.",
                link="/client",
            )

        # 15. Initial Audit Events
        if AuditEvent.objects.count() == 0:
            AuditEvent.objects.create(
                tenant=lexguard,
                actor=lex_admin,
                actor_email=lex_admin.email,
                action="SEED_INITIALIZED",
                target_model="Tenant",
                target_id=str(lexguard.id),
                changes={"message": "OmniNotary demo dataset loaded."},
                ip_address="127.0.0.1",
            )
            AuditEvent.objects.create(
                tenant=aegis,
                actor=aegis_admin,
                actor_email=aegis_admin.email,
                action="TENANT_PROVISIONED",
                target_model="Tenant",
                target_id=str(aegis.id),
                changes={"plan": aegis.plan},
                ip_address="127.0.0.1",
            )

        self.stdout.write(self.style.SUCCESS("OmniNotary seed_data completed successfully!"))
        self.stdout.write("Demo Accounts (Password: DemoPass123!):")
        self.stdout.write("  Platform Admin : platform@omniteckno.com")
        self.stdout.write("  Firm Admin     : admin@lexguard.demo")
        self.stdout.write("  Notary         : notary@lexguard.demo")
        self.stdout.write("  Lawyer         : lawyer@lexguard.demo")
        self.stdout.write("  Receptionist   : reception@lexguard.demo")
        self.stdout.write("  Client         : client@lexguard.demo")
        self.stdout.write("  Tenant B Admin : admin@aegis.demo")
