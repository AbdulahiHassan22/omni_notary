from django.db import models
from apps.clients.models import Client
from apps.tenancy.models import TenantScopedModel, User


class LegalMatter(TenantScopedModel):
    class Status(models.TextChoices):
        INTAKE = "INTAKE", "Intake"
        CONFLICT_CHECK = "CONFLICT_CHECK", "Conflict Check"
        ACTIVE = "ACTIVE", "Active"
        REVIEW = "REVIEW", "In Review"
        CLOSED = "CLOSED", "Closed"
        ARCHIVED = "ARCHIVED", "Archived"

    matter_number = models.CharField(max_length=40, db_index=True)
    title = models.CharField(max_length=240)
    category = models.CharField(max_length=80, default="General Corporate")
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="matters")
    responsible_lawyer = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="responsible_matters",
    )
    assigned_staff = models.ManyToManyField(
        User, blank=True, related_name="assigned_confidential_matters"
    )
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.INTAKE, db_index=True
    )
    is_confidential = models.BooleanField(default=False, db_index=True)
    description = models.TextField(blank=True, default="")
    opened_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "matter_number"], name="unique_matter_number_per_tenant"
            )
        ]
        indexes = [
            models.Index(fields=["tenant", "status"]),
            models.Index(fields=["tenant", "is_confidential"]),
        ]

    def __str__(self):
        return f"{self.matter_number} — {self.title}"


class MatterParty(TenantScopedModel):
    class PartyRole(models.TextChoices):
        OPPOSING_PARTY = "OPPOSING_PARTY", "Opposing Party"
        CO_COUNSEL = "CO_COUNSEL", "Co-Counsel"
        WITNESS = "WITNESS", "Witness"
        BENEFICIARY = "BENEFICIARY", "Beneficiary"

    matter = models.ForeignKey(LegalMatter, on_delete=models.CASCADE, related_name="parties")
    name = models.CharField(max_length=200)
    role_in_matter = models.CharField(max_length=32, choices=PartyRole.choices)
    contact_info = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.role_in_matter})"


class ConflictCheck(TenantScopedModel):
    class Resolution(models.TextChoices):
        CLEAR = "CLEAR", "Clear"
        WAIVED = "WAIVED", "Waived"
        CONFLICT_CONFIRMED = "CONFLICT_CONFIRMED", "Conflict Confirmed"

    matter = models.ForeignKey(
        LegalMatter, on_delete=models.CASCADE, related_name="conflict_checks"
    )
    searched_query = models.CharField(max_length=240)
    matches_found = models.JSONField(default=list, blank=True)
    resolution = models.CharField(max_length=24, choices=Resolution.choices)
    resolved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="resolved_conflicts"
    )
    resolved_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"ConflictCheck({self.searched_query}) — {self.resolution}"


class MatterTask(TenantScopedModel):
    class Priority(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"
        URGENT = "URGENT", "Urgent"

    class Status(models.TextChoices):
        TODO = "TODO", "To Do"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        IN_REVIEW = "IN_REVIEW", "In Review"
        DONE = "DONE", "Done"

    matter = models.ForeignKey(LegalMatter, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=240)
    description = models.TextField(blank=True, default="")
    assigned_to = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="matter_tasks"
    )
    priority = models.CharField(max_length=16, choices=Priority.choices, default=Priority.MEDIUM)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.TODO, db_index=True)
    due_date = models.DateField(null=True, blank=True, db_index=True)
    requires_review = models.BooleanField(default=False)

    class Meta:
        ordering = ["due_date", "-created_at"]
        indexes = [
            models.Index(fields=["tenant", "status", "due_date"]),
        ]

    def __str__(self):
        return f"{self.title} ({self.status})"


class Deadline(TenantScopedModel):
    matter = models.ForeignKey(LegalMatter, on_delete=models.CASCADE, related_name="deadlines")
    title = models.CharField(max_length=240)
    due_at = models.DateTimeField(db_index=True)
    reminder_sent = models.BooleanField(default=False)
    is_completed = models.BooleanField(default=False)

    class Meta:
        ordering = ["due_at"]

    def __str__(self):
        return f"{self.title} — {self.due_at}"
