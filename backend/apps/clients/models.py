from django.db import models
from apps.tenancy.models import TenantScopedModel, User


class Client(TenantScopedModel):
    class ClientType(models.TextChoices):
        INDIVIDUAL = "INDIVIDUAL", "Individual"
        BUSINESS = "BUSINESS", "Business"

    class KYCStatus(models.TextChoices):
        UNVERIFIED = "UNVERIFIED", "Unverified"
        PENDING = "PENDING", "Pending Review"
        VERIFIED = "VERIFIED", "Verified"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    user = models.OneToOneField(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="client_profile",
    )
    client_type = models.CharField(
        max_length=16, choices=ClientType.choices, default=ClientType.INDIVIDUAL
    )
    full_name = models.CharField(max_length=200)
    business_name = models.CharField(max_length=200, blank=True, default="")
    email = models.EmailField(db_index=True)
    phone = models.CharField(max_length=40, blank=True, default="")
    address = models.TextField(blank=True, default="")
    kyc_status = models.CharField(
        max_length=20, choices=KYCStatus.choices, default=KYCStatus.UNVERIFIED, db_index=True
    )
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["full_name"]
        indexes = [
            models.Index(fields=["tenant", "kyc_status"]),
            models.Index(fields=["tenant", "email"]),
        ]

    def __str__(self):
        return f"{self.full_name} ({self.kyc_status})"


class ClientConsent(TenantScopedModel):
    class ConsentType(models.TextChoices):
        TERMS_OF_SERVICE = "TERMS_OF_SERVICE", "Terms of Service"
        PRIVACY_NOTICE = "PRIVACY_NOTICE", "Privacy Notice"
        SIMULATED_ESIGN = "SIMULATED_ESIGN", "Simulated e-Signature Disclosure"
        DATA_PROCESSING = "DATA_PROCESSING", "Data Processing Consent"
        REMOTE_DEMO_NOTARY = "REMOTE_DEMO_NOTARY", "Remote Demo Notarization Consent"

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="consents")
    consent_type = models.CharField(max_length=40, choices=ConsentType.choices)
    accepted_at = models.DateTimeField(auto_now_add=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    policy_version = models.CharField(max_length=32, default="1.0-prototype")

    class Meta:
        ordering = ["-accepted_at"]

    def __str__(self):
        return f"{self.client.full_name} — {self.consent_type}"


class IdentityCheck(TenantScopedModel):
    class DocumentType(models.TextChoices):
        PASSPORT_DEMO = "PASSPORT_DEMO", "Passport (Simulated/Masked)"
        NATIONAL_ID_DEMO = "NATIONAL_ID_DEMO", "National ID (Simulated/Masked)"
        DRIVERS_LICENSE_DEMO = "DRIVERS_LICENSE_DEMO", "Driver's License (Simulated/Masked)"
        CORPORATE_REG = "CORPORATE_REG", "Corporate Registration Certificate"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        EXPIRED = "EXPIRED", "Expired"

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="identity_checks")
    document_type = models.CharField(max_length=40, choices=DocumentType.choices)
    document_number_masked = models.CharField(
        max_length=40,
        help_text="Synthetic/masked reference only (e.g., ****-4829). Never store real national IDs.",
    )
    evidence_file = models.FileField(upload_to="identity_evidence/%Y/%m/", null=True, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True
    )
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_identity_checks",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, default="")
    is_simulated = models.BooleanField(default=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["client", "status"]),
        ]

    def __str__(self):
        return f"ID Check {self.document_type} ({self.status}) — {self.client.full_name}"
