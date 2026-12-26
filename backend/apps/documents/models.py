from django.db import models
from apps.clients.models import Client
from apps.legal.models import LegalMatter
from apps.notary.models import Appointment
from apps.tenancy.models import TenantScopedModel, User


class Template(TenantScopedModel):
    class Category(models.TextChoices):
        NOTARY = "NOTARY", "Notary"
        LEGAL = "LEGAL", "Legal"

    name = models.CharField(max_length=200)
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.NOTARY)
    body_html = models.TextField(help_text="HTML template supporting {{variable}} placeholders.")
    schema_fields = models.JSONField(default=list, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.category})"


class Document(TenantScopedModel):
    class Category(models.TextChoices):
        NOTARY = "NOTARY", "Notarial Instrument"
        LEGAL = "LEGAL", "Legal Filing"
        IDENTITY = "IDENTITY", "Identity Record"
        CONTRACT = "CONTRACT", "Contract"
        INVOICE = "INVOICE", "Invoice"
        OTHER = "OTHER", "Other"

    title = models.CharField(max_length=240)
    category = models.CharField(max_length=24, choices=Category.choices, default=Category.OTHER)
    client = models.ForeignKey(
        Client, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    matter = models.ForeignKey(
        LegalMatter, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    appointment = models.ForeignKey(
        Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name="documents"
    )
    tags = models.JSONField(default=list, blank=True)
    is_restricted = models.BooleanField(default=False)
    uploaded_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="uploaded_documents"
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "category"]),
            models.Index(fields=["tenant", "client"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.category})"


class DocumentVersion(TenantScopedModel):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="versions")
    version_number = models.PositiveIntegerField()
    file = models.FileField(upload_to="documents/%Y/%m/")
    original_filename = models.CharField(max_length=255, blank=True, default="")
    content_type = models.CharField(max_length=120, blank=True, default="application/pdf")
    file_size = models.PositiveIntegerField(default=0)
    checksum_sha256 = models.CharField(max_length=64, db_index=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="document_versions"
    )
    change_note = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-version_number"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "version_number"], name="unique_doc_version_number"
            )
        ]

    def __str__(self):
        return f"{self.document.title} v{self.version_number}"


class Approval(TenantScopedModel):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="approvals")
    matter = models.ForeignKey(
        LegalMatter, on_delete=models.SET_NULL, null=True, blank=True, related_name="approvals"
    )
    requested_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="requested_approvals"
    )
    approver = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="assigned_approvals"
    )
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    comments = models.TextField(blank=True, default="")
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Approval({self.document.title}) — {self.status}"


class SignatureRecord(TenantScopedModel):
    class SignatureType(models.TextChoices):
        DEMO_ESIGN = "DEMO_ESIGN", "Demo e-Signature (Simulated)"
        DEMO_NOTARY_SEAL = "DEMO_NOTARY_SEAL", "Demo Notary Seal (Simulated)"

    document_version = models.ForeignKey(
        DocumentVersion, on_delete=models.CASCADE, related_name="signatures"
    )
    signer_name = models.CharField(max_length=200)
    signer_role = models.CharField(max_length=60)
    signature_type = models.CharField(
        max_length=32, choices=SignatureType.choices, default=SignatureType.DEMO_ESIGN
    )
    signed_at = models.DateTimeField(auto_now_add=True)
    verification_hash = models.CharField(max_length=128, db_index=True)
    is_simulated = models.BooleanField(default=True)
    disclaimer = models.CharField(
        max_length=255,
        default="SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED",
    )

    class Meta:
        ordering = ["-signed_at"]

    def __str__(self):
        return f"{self.signature_type} by {self.signer_name}"
