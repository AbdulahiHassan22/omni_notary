from datetime import timedelta
from decimal import Decimal
from tempfile import TemporaryDirectory

from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.billing.models import Invoice
from apps.clients.models import Client, IdentityCheck
from apps.documents.models import Approval, Document, DocumentVersion, Template
from apps.legal.models import LegalMatter, MatterTask
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry, Service
from apps.tenancy.models import Office, Tenant, User


class OmniNotaryWorkflowTests(TestCase):
    def setUp(self):
        self.now = timezone.now()

        # Tenants
        self.tenant_a = Tenant.objects.create(
            name="LexGuard Test", slug="lex-test", tax_rate=Decimal("0.1000")
        )
        self.tenant_b = Tenant.objects.create(
            name="Aegis Test", slug="aegis-test", tax_rate=Decimal("0.0500")
        )

        self.office_a = Office.objects.create(
            tenant=self.tenant_a, name="HQ A", address="1 Main St", city="City A"
        )
        self.office_b = Office.objects.create(
            tenant=self.tenant_b, name="HQ B", address="2 Main St", city="City B"
        )

        # Users
        self.platform_admin = User.objects.create_user(
            "plat@omni.test", "Pass1234!", role=User.Role.PLATFORM_ADMIN
        )
        self.admin_a = User.objects.create_user(
            "admin@a.test", "Pass1234!", role=User.Role.FIRM_ADMIN, tenant=self.tenant_a
        )
        self.notary_a = User.objects.create_user(
            "notary@a.test", "Pass1234!", role=User.Role.NOTARY, tenant=self.tenant_a
        )
        self.lawyer_a = User.objects.create_user(
            "lawyer@a.test", "Pass1234!", role=User.Role.LAWYER, tenant=self.tenant_a
        )
        self.other_lawyer_a = User.objects.create_user(
            "lawyer2@a.test", "Pass1234!", role=User.Role.LAWYER, tenant=self.tenant_a
        )
        self.client_user_a = User.objects.create_user(
            "client@a.test", "Pass1234!", role=User.Role.CLIENT, tenant=self.tenant_a
        )
        self.admin_b = User.objects.create_user(
            "admin@b.test", "Pass1234!", role=User.Role.FIRM_ADMIN, tenant=self.tenant_b
        )

        # Clients
        self.client_a = Client.objects.create(
            tenant=self.tenant_a,
            user=self.client_user_a,
            full_name="Alice Client",
            email="client@a.test",
        )
        self.client_b = Client.objects.create(
            tenant=self.tenant_b,
            full_name="Bob External",
            email="bob@b.test",
        )

        # Services
        self.service_a = Service.objects.create(
            tenant=self.tenant_a,
            name="Affidavit Service",
            category=Service.Category.AFFIDAVIT,
            base_fee=Decimal("50.00"),
            duration_minutes=30,
        )

        self.api = APIClient()

    def _auth(self, user):
        self.api.force_authenticate(user=user)

    def test_notarial_status_and_related_records_cannot_bypass_workflow(self):
        appointment = Appointment.objects.create(
            tenant=self.tenant_a, office=self.office_a, client=self.client_a,
            service=self.service_a, scheduled_start=self.now,
            scheduled_end=self.now + timedelta(minutes=30), reference_code="APT-GUARD",
        )
        self._auth(self.notary_a)
        payload = {
            "appointment": str(appointment.id), "client": str(self.client_a.id),
            "service": str(self.service_a.id), "act_type": "AFFIDAVIT", "status": "COMPLETED",
        }
        self.assertEqual(self.api.post("/api/v1/notarial-acts/", payload, format="json").status_code, 400)
        payload["status"] = "READY"
        payload["client"] = str(self.client_b.id)
        self.assertEqual(self.api.post("/api/v1/notarial-acts/", payload, format="json").status_code, 400)
        payload["client"] = str(self.client_a.id)
        response = self.api.post("/api/v1/notarial-acts/", payload, format="json")
        self.assertEqual(response.status_code, 201)
        act_id = response.data["id"]
        self.assertEqual(self.api.patch(f"/api/v1/notarial-acts/{act_id}/", {"status": "COMPLETED"}, format="json").status_code, 400)
        self.assertEqual(self.api.patch(f"/api/v1/appointments/{appointment.id}/", {"status": "COMPLETED"}, format="json").status_code, 400)
        self._auth(self.client_user_a)
        self.assertEqual(self.api.patch(f"/api/v1/notarial-acts/{act_id}/", {"status": "VOIDED"}, format="json").status_code, 403)

    def test_matter_status_changes_require_authorized_transition(self):
        matter = LegalMatter.objects.create(
            tenant=self.tenant_a, matter_number="MAT-GUARD", title="Guard",
            client=self.client_a, responsible_lawyer=self.lawyer_a,
        )
        self._auth(self.lawyer_a)
        self.assertEqual(self.api.patch(f"/api/v1/matters/{matter.id}/", {"status": "ACTIVE"}, format="json").status_code, 400)
        self.assertEqual(self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "ACTIVE"}, format="json").status_code, 400)
        self._auth(self.client_user_a)
        self.assertEqual(self.api.patch(f"/api/v1/matters/{matter.id}/", {"title": "Changed"}, format="json").status_code, 403)
        matter.refresh_from_db()
        self.assertEqual(matter.status, LegalMatter.Status.INTAKE)
        self.assertEqual(matter.title, "Guard")

    def test_document_upload_obeys_matter_and_client_access(self):
        other_client = Client.objects.create(tenant=self.tenant_a, full_name="Other", email="other@a.test")
        matter = LegalMatter.objects.create(
            tenant=self.tenant_a, matter_number="MAT-PRIVATE", title="Private",
            client=other_client, responsible_lawyer=self.lawyer_a, is_confidential=True,
        )
        private_document = Document.objects.create(
            tenant=self.tenant_a, title="Private", client=other_client, matter=matter,
        )
        self._auth(self.client_user_a)
        response = self.api.post("/api/v1/documents/upload/", {
            "document_id": str(private_document.id),
            "file": SimpleUploadedFile("sample.pdf", b"sample"),
        }, format="multipart")
        self.assertEqual(response.status_code, 404)
        response = self.api.post("/api/v1/documents/upload/", {
            "matter": str(matter.id), "file": SimpleUploadedFile("sample.pdf", b"sample"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)
        self.assertFalse(private_document.versions.exists())
        self._auth(self.other_lawyer_a)
        response = self.api.post("/api/v1/documents/upload/", {
            "document_id": str(private_document.id), "file": SimpleUploadedFile("sample.pdf", b"sample"),
        }, format="multipart")
        self.assertEqual(response.status_code, 404)
        response = self.api.post("/api/v1/documents/upload/", {
            "file": SimpleUploadedFile("malware.exe", b"sample"),
        }, format="multipart")
        self.assertEqual(response.status_code, 400)

    @override_settings(DEBUG=True)
    def test_media_is_not_publicly_served(self):
        response = self.api.get("/media/documents/example.pdf")
        self.assertEqual(response.status_code, 404)

    def test_identity_evidence_download_requires_access(self):
        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            check = IdentityCheck.objects.create(
                tenant=self.tenant_a, client=self.client_a,
                document_type=IdentityCheck.DocumentType.PASSPORT_DEMO,
                document_number_masked="****-1234",
                evidence_file=SimpleUploadedFile("sample.pdf", b"sample evidence"),
            )
            self._auth(self.client_user_a)
            response = self.api.get(f"/api/v1/identity-checks/{check.id}/evidence/")
            self.assertEqual(response.status_code, 200)
            self.assertEqual(b"".join(response.streaming_content), b"sample evidence")
            response.close()
            self._auth(self.admin_b)
            self.assertEqual(self.api.get(f"/api/v1/identity-checks/{check.id}/evidence/").status_code, 404)

    def test_firm_admin_cannot_promote_user_to_platform_or_move_tenant(self):
        self._auth(self.admin_a)
        url = f"/api/v1/users/{self.notary_a.id}/"
        self.assertEqual(self.api.patch(url, {"role": "PLATFORM_ADMIN"}, format="json").status_code, 403)
        self.assertEqual(self.api.patch(url, {"tenant": str(self.tenant_b.id)}, format="json").status_code, 403)
        self.notary_a.refresh_from_db()
        self.assertEqual(self.notary_a.role, User.Role.NOTARY)
        self.assertEqual(self.notary_a.tenant_id, self.tenant_a.id)

    def test_invoice_status_and_amounts_cannot_be_forged(self):
        invoice = Invoice.objects.create(
            tenant=self.tenant_a, client=self.client_a, invoice_number="INV-GUARD",
            total_amount=Decimal("50.00"),
        )
        self._auth(self.client_user_a)
        self.assertEqual(self.api.patch(f"/api/v1/invoices/{invoice.id}/", {"status": "PAID"}, format="json").status_code, 403)
        self.assertEqual(self.api.post(f"/api/v1/invoices/{invoice.id}/payments/", {
            "amount": "51.00", "method": "SIMULATED_CARD",
        }, format="json").status_code, 400)
        self._auth(self.admin_a)
        self.assertEqual(self.api.post(f"/api/v1/invoices/{invoice.id}/payments/", {
            "amount": "1.00", "method": "SIMULATED_CARD", "is_refund": True,
        }, format="json").status_code, 400)
        response = self.api.post("/api/v1/invoices/", {
            "client": str(self.client_b.id), "lines": [{"description": "Fee", "unit_price": "10.00"}],
        }, format="json")
        self.assertEqual(response.status_code, 400)
        invoice.refresh_from_db()
        self.assertEqual(invoice.status, Invoice.Status.ISSUED)

    def test_client_cannot_attach_message_to_another_clients_matter(self):
        matter = LegalMatter.objects.create(
            tenant=self.tenant_a, matter_number="MAT-OTHER", title="Other",
            client=Client.objects.create(tenant=self.tenant_a, full_name="Other", email="other@a.test"),
        )
        self._auth(self.client_user_a)
        response = self.api.post("/api/v1/messages/", {
            "client": str(self.client_a.id), "matter": str(matter.id), "body": "Hello",
        }, format="json")
        self.assertEqual(response.status_code, 400)

    def test_login_accepts_email_and_legacy_username(self):
        email_login = self.api.post(
            "/api/v1/auth/login/",
            {"email": "ADMIN@A.TEST", "password": "Pass1234!"},
            format="json",
        )
        self.assertEqual(email_login.status_code, 200)
        self.assertEqual(email_login.data["user"]["id"], str(self.admin_a.id))

        username_login = self.api.post(
            "/api/v1/auth/login/",
            {"username": "admin@a.test", "password": "Pass1234!"},
            format="json",
        )
        self.assertEqual(username_login.status_code, 200)
        self.assertEqual(username_login.data["user"]["id"], str(self.admin_a.id))

    def test_role_restricted_notary_and_report_endpoints(self):
        receptionist = User.objects.create_user(
            "reception@a.test", "Pass1234!", role=User.Role.RECEPTIONIST, tenant=self.tenant_a
        )
        self._auth(receptionist)
        self.assertEqual(self.api.get("/api/v1/appointments/").status_code, 200)
        for endpoint in (
            "/api/v1/identity-checks/",
            "/api/v1/notarial-acts/",
            "/api/v1/journal-entries/",
            "/api/v1/reports/overview/",
            "/api/v1/reports/export/?type=financial",
        ):
            self.assertEqual(self.api.get(endpoint).status_code, 403, endpoint)

        self._auth(self.admin_a)
        self.assertEqual(self.api.get("/api/v1/reports/overview/").status_code, 200)

    def test_1_cross_tenant_isolation_and_platform_admin_privacy(self):
        # Admin A cannot view Client B
        self._auth(self.admin_a)
        res = self.api.get(f"/api/v1/clients/{self.client_b.id}/")
        self.assertIn(res.status_code, (403, 404))

        list_res = self.api.get("/api/v1/clients/")
        self.assertEqual(list_res.status_code, 200)
        ids = [item["id"] for item in list_res.data["results"]]
        self.assertIn(str(self.client_a.id), ids)
        self.assertNotIn(str(self.client_b.id), ids)

        # Platform Admin strictly blocked from private tenant endpoints
        self._auth(self.platform_admin)
        for endpoint in [
            "/api/v1/clients/",
            "/api/v1/identity-checks/",
            "/api/v1/matters/",
            "/api/v1/documents/",
            "/api/v1/messages/",
        ]:
            blocked = self.api.get(endpoint)
            self.assertEqual(blocked.status_code, 403, f"Expected 403 for PLATFORM_ADMIN on {endpoint}")

        # Platform Admin CAN view tenants and audit logs
        tenants_res = self.api.get("/api/v1/tenants/")
        self.assertEqual(tenants_res.status_code, 200)
        self.assertEqual(tenants_res.data["count"], 2)

        # Confidential matter hidden from unassigned lawyer
        conf_matter = LegalMatter.objects.create(
            tenant=self.tenant_a,
            matter_number="MAT-CONF-1",
            title="Secret Merger",
            client=self.client_a,
            responsible_lawyer=self.lawyer_a,
            is_confidential=True,
        )
        self._auth(self.other_lawyer_a)
        self.assertEqual(self.api.get(f"/api/v1/matters/{conf_matter.id}/").status_code, 404)
        self._auth(self.lawyer_a)
        self.assertEqual(self.api.get(f"/api/v1/matters/{conf_matter.id}/").status_code, 200)

    def test_2_appointment_double_booking_prevented(self):
        start = self.now + timedelta(days=1)
        end = start + timedelta(minutes=30)

        appt1 = Appointment.objects.create(
            tenant=self.tenant_a,
            office=self.office_a,
            client=self.client_a,
            service=self.service_a,
            assigned_staff=self.notary_a,
            scheduled_start=start,
            scheduled_end=end,
            status=Appointment.Status.CONFIRMED,
            reference_code="APT-1",
        )
        self.assertEqual(appt1.status, Appointment.Status.CONFIRMED)

        appt2 = Appointment.objects.create(
            tenant=self.tenant_a,
            office=self.office_a,
            client=self.client_a,
            service=self.service_a,
            assigned_staff=self.notary_a,
            scheduled_start=start + timedelta(minutes=15),
            scheduled_end=end + timedelta(minutes=15),
            status=Appointment.Status.REQUESTED,
            reference_code="APT-2",
        )

        self._auth(self.notary_a)
        res = self.api.patch(f"/api/v1/appointments/{appt2.id}/", {"status": "CONFIRMED"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.data["error"]["code"], "VALIDATION_ERROR")

    def test_3_notarial_act_completion_gates_and_journal_sequence(self):
        appt = Appointment.objects.create(
            tenant=self.tenant_a,
            office=self.office_a,
            client=self.client_a,
            service=self.service_a,
            assigned_staff=self.notary_a,
            scheduled_start=self.now,
            scheduled_end=self.now + timedelta(minutes=30),
            status=Appointment.Status.CONFIRMED,
            reference_code="APT-GATE",
        )
        act = NotarialAct.objects.create(
            tenant=self.tenant_a,
            appointment=appt,
            notary=self.notary_a,
            client=self.client_a,
            service=self.service_a,
            act_type="AFFIDAVIT",
            status=NotarialAct.Status.READY,
        )

        # Gate 1: Non-notary blocked
        self._auth(self.lawyer_a)
        res_g1 = self.api.post(f"/api/v1/notarial-acts/{act.id}/complete/")
        self.assertEqual(res_g1.status_code, 403)

        # Gate 2: Blocked without approved non-expired ID check
        self._auth(self.notary_a)
        res_g2 = self.api.post(f"/api/v1/notarial-acts/{act.id}/complete/")
        self.assertEqual(res_g2.status_code, 400)

        # Approve ID check
        IdentityCheck.objects.create(
            tenant=self.tenant_a,
            client=self.client_a,
            document_type=IdentityCheck.DocumentType.PASSPORT_DEMO,
            document_number_masked="****-9999",
            status=IdentityCheck.Status.APPROVED,
            reviewed_by=self.notary_a,
            reviewed_at=self.now,
            expires_at=self.now + timedelta(days=90),
        )

        # Gate 3: Blocked without attached DocumentVersion
        res_g3 = self.api.post(f"/api/v1/notarial-acts/{act.id}/complete/")
        self.assertEqual(res_g3.status_code, 400)

        # Attach Document + DocumentVersion
        doc = Document.objects.create(
            tenant=self.tenant_a,
            title="Test Affidavit",
            category=Document.Category.NOTARY,
            client=self.client_a,
            appointment=appt,
        )
        DocumentVersion.objects.create(
            tenant=self.tenant_a,
            document=doc,
            version_number=1,
            file=ContentFile(b"%PDF-1.4 test content", name="test.pdf"),
            original_filename="test.pdf",
            checksum_sha256="a" * 64,
            created_by=self.notary_a,
        )

        # Now succeeds!
        ok_res = self.api.post(f"/api/v1/notarial-acts/{act.id}/complete/", {"outcome_notes": "Sealed"}, format="json")
        self.assertEqual(ok_res.status_code, 200)
        seq = ok_res.data["journal_entry"]["sequence_number"]
        self.assertTrue(seq.endswith("-0001"))

        act.refresh_from_db()
        appt.refresh_from_db()
        self.assertEqual(act.status, NotarialAct.Status.COMPLETED)
        self.assertEqual(appt.status, Appointment.Status.COMPLETED)

    def test_4_journal_entry_immutability_and_correction(self):
        entry = NotaryJournalEntry.objects.create(
            tenant=self.tenant_a,
            sequence_number="NJ-2026-0001",
            notary_name="Clara Test",
            client_name="Alice Client",
            act_type="AFFIDAVIT",
            fee_charged=Decimal("50.00"),
        )
        self._auth(self.notary_a)

        self.assertEqual(self.api.patch(f"/api/v1/journal-entries/{entry.id}/", {"fee_charged": "99.00"}).status_code, 403)
        self.assertEqual(self.api.put(f"/api/v1/journal-entries/{entry.id}/", {"fee_charged": "99.00"}).status_code, 403)
        self.assertEqual(self.api.delete(f"/api/v1/journal-entries/{entry.id}/").status_code, 403)

        corr_res = self.api.post(
            f"/api/v1/journal-entries/{entry.id}/correct/",
            {"correction_note": "Fee adjusted per waiver", "fee_charged": "25.00"},
            format="json",
        )
        self.assertEqual(corr_res.status_code, 201)
        self.assertTrue(corr_res.data["is_correction"])
        self.assertEqual(corr_res.data["previous_entry"], entry.id)

    def test_5_legal_matter_transition_and_closure_gates(self):
        matter = LegalMatter.objects.create(
            tenant=self.tenant_a,
            matter_number="MAT-2026-0099",
            title="Acquisition Review",
            client=self.client_a,
            responsible_lawyer=self.lawyer_a,
            status=LegalMatter.Status.CONFLICT_CHECK,
        )
        self._auth(self.lawyer_a)

        # Cannot go CONFLICT_CHECK -> ACTIVE without CLEAR/WAIVED conflict check
        bad = self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "ACTIVE"}, format="json")
        self.assertEqual(bad.status_code, 400)

        # Record CLEAR conflict check
        cc = self.api.post(
            f"/api/v1/matters/{matter.id}/conflict-checks/",
            {"searched_query": "Alice Client", "resolution": "CLEAR"},
            format="json",
        )
        self.assertEqual(cc.status_code, 201)

        ok = self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "ACTIVE"}, format="json")
        self.assertEqual(ok.status_code, 200)

        # Add incomplete task and pending approval -> blocks CLOSED
        task = MatterTask.objects.create(
            tenant=self.tenant_a, matter=matter, title="Draft contract", status=MatterTask.Status.TODO
        )
        doc = Document.objects.create(tenant=self.tenant_a, title="Contract", client=self.client_a, matter=matter)
        approval = Approval.objects.create(tenant=self.tenant_a, document=doc, matter=matter, status=Approval.Status.PENDING)

        block_close = self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "CLOSED"}, format="json")
        self.assertEqual(block_close.status_code, 400)

        # Complete task, still blocked by pending approval
        task.status = MatterTask.Status.DONE
        task.save()
        block_close2 = self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "CLOSED"}, format="json")
        self.assertEqual(block_close2.status_code, 400)

        # Approve -> now closes cleanly
        approval.status = Approval.Status.APPROVED
        approval.save()
        ok_close = self.api.post(f"/api/v1/matters/{matter.id}/transition/", {"status": "CLOSED"}, format="json")
        self.assertEqual(ok_close.status_code, 200)
        self.assertEqual(ok_close.data["status"], "CLOSED")

    def test_6_invoice_calculation_and_payment_transitions(self):
        self._auth(self.admin_a)
        res = self.api.post(
            "/api/v1/invoices/",
            {
                "client": str(self.client_a.id),
                "discount_amount": "20.00",
                "lines": [
                    {"description": "Service 1", "quantity": 2, "unit_price": "50.00"},
                    {"description": "Service 2", "quantity": 1, "unit_price": "120.00"},
                ],
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        # subtotal=220, discount=20 -> taxable=200, tax(10%)=20 -> total=220
        self.assertEqual(res.data["subtotal"], "220.00")
        self.assertEqual(res.data["tax_amount"], "20.00")
        self.assertEqual(res.data["total_amount"], "220.00")

        inv_id = res.data["id"]

        # Partial payment
        p1 = self.api.post(
            f"/api/v1/invoices/{inv_id}/payments/",
            {"amount": "100.00", "method": "SIMULATED_CARD"},
            format="json",
        )
        self.assertEqual(p1.status_code, 201)
        self.assertEqual(p1.data["invoice"]["status"], Invoice.Status.PARTIALLY_PAID)

        # Final payment
        p2 = self.api.post(
            f"/api/v1/invoices/{inv_id}/payments/",
            {"amount": "120.00", "method": "BANK_TRANSFER"},
            format="json",
        )
        self.assertEqual(p2.status_code, 201)
        self.assertEqual(p2.data["invoice"]["status"], Invoice.Status.PAID)

    def test_7_template_pdf_generation(self):
        tpl = Template.objects.create(
            tenant=self.tenant_a,
            name="Quick Affidavit",
            category=Template.Category.NOTARY,
            body_html="<p>Affiant: {{name}}</p>",
            schema_fields=["name"],
        )
        self._auth(self.notary_a)
        res = self.api.post(
            f"/api/v1/templates/{tpl.id}/generate/",
            {"title": "Alice Affidavit", "context": {"name": "Alice Client"}, "client": str(self.client_a.id)},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["version"]["version_number"], 1)
        self.assertGreater(res.data["version"]["file_size"], 500)
