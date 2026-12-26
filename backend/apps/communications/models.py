from django.db import models
from apps.clients.models import Client
from apps.legal.models import LegalMatter
from apps.notary.models import Appointment
from apps.tenancy.models import TenantScopedModel, User


class Message(TenantScopedModel):
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="messages")
    matter = models.ForeignKey(
        LegalMatter, on_delete=models.SET_NULL, null=True, blank=True, related_name="messages"
    )
    appointment = models.ForeignKey(
        Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name="messages"
    )
    sender = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True, related_name="sent_messages"
    )
    body = models.TextField()
    is_internal_note = models.BooleanField(default=False)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"Msg by {self.sender} ({'internal' if self.is_internal_note else 'client'})"


class Notification(TenantScopedModel):
    recipient = models.ForeignKey(User, on_delete=models.CASCADE, related_name="notifications")
    title = models.CharField(max_length=200)
    body = models.TextField()
    link = models.CharField(max_length=255, blank=True, default="")
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "is_read", "-created_at"]),
        ]

    def __str__(self):
        return f"{self.title} -> {self.recipient.email}"
