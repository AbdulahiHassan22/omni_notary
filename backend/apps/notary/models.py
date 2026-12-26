from decimal import Decimal
from django.db import models
from apps.clients.models import Client
from apps.tenancy.models import Office, TenantScopedModel, User


class Service(TenantScopedModel):
    class Category(models.TextChoices):
        AFFIDAVIT = "AFFIDAVIT", "Affidavit"
        ACKNOWLEDGMENT = "ACKNOWLEDGMENT", "Acknowledgment"
        CERTIFIED_COPY = "CERTIFIED_COPY", "Certified Copy"
        WITNESSING = "WITNESSING", "Witnessing"
        CUSTOM = "CUSTOM", "Custom"

    name = models.CharField(max_length=200)
    category = models.CharField(max_length=32, choices=Category.choices, default=Category.AFFIDAVIT)
    description = models.TextField(blank=True, default="")
    base_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    duration_minutes = models.PositiveIntegerField(default=30)
    requires_id_verification = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["tenant", "is_active", "category"]),
        ]

    def __str__(self):
        return f"{self.name} (${self.base_fee})"


class Appointment(TenantScopedModel):
    class Mode(models.TextChoices):
        IN_PERSON = "IN_PERSON", "In Person"
        REMOTE_DEMO = "REMOTE_DEMO", "Remote (Simulated Demo)"

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        CONFIRMED = "CONFIRMED", "Confirmed"
        RESCHEDULED = "RESCHEDULED", "Rescheduled"
        NEEDS_EVIDENCE = "NEEDS_EVIDENCE", "Needs Evidence"
        COMPLETED = "COMPLETED", "Completed"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"

    office = models.ForeignKey(Office, on_delete=models.CASCADE, related_name="appointments")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="appointments")
    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="appointments")
    assigned_staff = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_appointments",
    )
    mode = models.CharField(max_length=20, choices=Mode.choices, default=Mode.IN_PERSON)
    scheduled_start = models.DateTimeField(db_index=True)
    scheduled_end = models.DateTimeField(db_index=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.REQUESTED, db_index=True
    )
    notes = models.TextField(blank=True, default="")
    reference_code = models.CharField(max_length=40, blank=True, default="", db_index=True)

    class Meta:
        ordering = ["scheduled_start"]
        indexes = [
            models.Index(fields=["tenant", "status", "scheduled_start"]),
            models.Index(fields=["assigned_staff", "scheduled_start", "scheduled_end"]),
        ]

    def __str__(self):
        return f"{self.service.name} — {self.client.full_name} ({self.status})"


class NotarialAct(TenantScopedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        READY = "READY", "Ready"
        COMPLETED = "COMPLETED", "Completed"
        VOIDED = "VOIDED", "Voided"

    appointment = models.ForeignKey(
        Appointment, on_delete=models.CASCADE, related_name="notarial_acts"
    )
    notary = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="notarial_acts"
    )
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="notarial_acts")
    service = models.ForeignKey(Service, on_delete=models.PROTECT, related_name="notarial_acts")
    act_type = models.CharField(max_length=60)
    participants = models.JSONField(default=list, blank=True)
    location_text = models.CharField(max_length=255, blank=True, default="")
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True
    )
    outcome_notes = models.TextField(blank=True, default="")
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status"]),
        ]

    def __str__(self):
        return f"Act {self.act_type} — {self.client.full_name} ({self.status})"


class NotaryJournalEntry(TenantScopedModel):
    """
    Append-only sequential notary journal ledger.
    Completed entries CANNOT be updated or deleted; corrections require a new entry
    referencing `previous_entry`.
    """

    notarial_act = models.OneToOneField(
        NotarialAct,
        on_delete=models.PROTECT,
        related_name="journal_entry",
        null=True,
        blank=True,
    )
    sequence_number = models.CharField(max_length=40, db_index=True)
    recorded_at = models.DateTimeField(auto_now_add=True, db_index=True)
    notary_name = models.CharField(max_length=200)
    client_name = models.CharField(max_length=200)
    act_type = models.CharField(max_length=60)
    id_check_reference = models.CharField(max_length=120, blank=True, default="")
    evidence_document_ids = models.JSONField(default=list, blank=True)
    fee_charged = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("0.00"))
    previous_entry = models.ForeignKey(
        "self",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="corrections",
    )
    correction_note = models.TextField(blank=True, default="")
    is_correction = models.BooleanField(default=False)
    seal_hash = models.CharField(max_length=128, blank=True, default="")

    class Meta:
        ordering = ["-recorded_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "sequence_number"], name="unique_journal_seq_per_tenant"
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "sequence_number"]),
        ]

    def __str__(self):
        return f"{self.sequence_number} — {self.client_name} ({self.act_type})"
