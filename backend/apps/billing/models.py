from decimal import Decimal
from django.db import models
from apps.clients.models import Client
from apps.legal.models import LegalMatter
from apps.notary.models import Appointment
from apps.tenancy.models import BaseUUIDModel, TenantScopedModel


class Invoice(TenantScopedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ISSUED = "ISSUED", "Issued"
        PARTIALLY_PAID = "PARTIALLY_PAID", "Partially Paid"
        PAID = "PAID", "Paid"
        REFUNDED = "REFUNDED", "Refunded"
        VOID = "VOID", "Void"

    invoice_number = models.CharField(max_length=40, db_index=True)
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name="invoices")
    matter = models.ForeignKey(
        LegalMatter, on_delete=models.SET_NULL, null=True, blank=True, related_name="invoices"
    )
    appointment = models.ForeignKey(
        Appointment, on_delete=models.SET_NULL, null=True, blank=True, related_name="invoices"
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.ISSUED, db_index=True
    )
    subtotal = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "invoice_number"], name="unique_invoice_number_per_tenant"
            )
        ]

    def __str__(self):
        return f"{self.invoice_number} — {self.client.full_name} ({self.status})"


class InvoiceLine(BaseUUIDModel):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="lines")
    description = models.CharField(max_length=255)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal("1.00"))
    unit_price = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    line_total = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["created_at"]

    def save(self, *args, **kwargs):
        self.line_total = (Decimal(str(self.quantity)) * Decimal(str(self.unit_price))).quantize(
            Decimal("0.01")
        )
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.description} ({self.line_total})"


class Payment(TenantScopedModel):
    class Method(models.TextChoices):
        SIMULATED_CARD = "SIMULATED_CARD", "Simulated Card Payment"
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer (Demo)"
        CASH = "CASH", "Cash"

    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=24, choices=Method.choices, default=Method.SIMULATED_CARD)
    reference_code = models.CharField(max_length=80, blank=True, default="")
    is_refund = models.BooleanField(default=False)
    is_simulated = models.BooleanField(default=True)
    paid_at = models.DateTimeField(auto_now_add=True)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-paid_at"]

    def __str__(self):
        prefix = "REFUND " if self.is_refund else ""
        return f"{prefix}{self.amount} on {self.invoice.invoice_number}"
