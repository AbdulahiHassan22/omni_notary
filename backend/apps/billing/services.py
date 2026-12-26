from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from apps.billing.models import Invoice, InvoiceLine, Payment
from apps.tenancy.models import Tenant
from apps.tenancy.services import log_audit_event


def generate_invoice_number(tenant) -> str:
    year = timezone.now().year
    prefix = f"INV-{year}-"
    existing = (
        Invoice.objects.select_for_update()
        .filter(tenant=tenant, invoice_number__startswith=prefix)
        .order_by("-invoice_number")
        .values_list("invoice_number", flat=True)
        .first()
    )
    if existing:
        try:
            last_num = int(existing.split("-")[-1])
        except ValueError:
            last_num = Invoice.objects.filter(tenant=tenant).count()
        next_num = last_num + 1
    else:
        next_num = 1
    return f"{prefix}{next_num:04d}"


def recalculate_invoice(invoice: Invoice) -> Invoice:
    subtotal = sum((line.line_total for line in InvoiceLine.objects.filter(invoice=invoice)), Decimal("0.00"))
    discount = Decimal(str(invoice.discount_amount or "0.00"))
    taxable = max(subtotal - discount, Decimal("0.00"))
    tax_rate = Decimal(str(invoice.tenant.tax_rate or "0.00"))
    tax_amount = (taxable * tax_rate).quantize(Decimal("0.01"))
    total = (taxable + tax_amount).quantize(Decimal("0.01"))

    invoice.subtotal = subtotal.quantize(Decimal("0.01"))
    invoice.tax_amount = tax_amount
    invoice.total_amount = total
    invoice.save(update_fields=["subtotal", "tax_amount", "total_amount", "updated_at"])
    return invoice


@transaction.atomic
def create_invoice_with_lines(*, tenant, validated_data: dict, lines_data: list, actor, request=None) -> Invoice:
    Tenant.objects.select_for_update().get(pk=tenant.pk)
    invoice_number = generate_invoice_number(tenant)
    invoice = Invoice.objects.create(
        tenant=tenant,
        invoice_number=invoice_number,
        **validated_data,
    )
    for line in lines_data:
        InvoiceLine.objects.create(
            invoice=invoice,
            description=line["description"],
            quantity=Decimal(str(line.get("quantity", 1))),
            unit_price=Decimal(str(line.get("unit_price", 0))),
        )
    recalculate_invoice(invoice)
    log_audit_event(
        action="INVOICE_CREATED",
        target_model="Invoice",
        target_id=invoice.id,
        tenant=tenant,
        actor=actor,
        changes={
            "invoice_number": invoice.invoice_number,
            "total_amount": str(invoice.total_amount),
            "tax_amount": str(invoice.tax_amount),
        },
        request=request,
    )
    return invoice


@transaction.atomic
def record_payment(*, invoice: Invoice, amount, method: str, reference_code: str = "", is_refund: bool = False, notes: str = "", actor=None, request=None) -> Payment:
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    amt = Decimal(str(amount)).quantize(Decimal("0.01"))
    if amt <= Decimal("0.00"):
        raise ValidationError({"amount": "Payment amount must be greater than zero."})
    if invoice.status == Invoice.Status.VOID:
        raise ValidationError({"invoice": "Cannot record payment on a VOID invoice."})
    net_before = sum(
        (-p.amount if p.is_refund else p.amount for p in Payment.objects.filter(invoice=invoice)),
        Decimal("0.00"),
    )
    if is_refund and amt > net_before:
        raise ValidationError({"amount": "Refund cannot exceed the amount paid."})
    if not is_refund and amt > invoice.total_amount - net_before:
        raise ValidationError({"amount": "Payment cannot exceed the outstanding balance."})

    if not reference_code:
        prefix = "REF" if is_refund else "SIM"
        reference_code = f"{prefix}-{timezone.now().strftime('%Y%m%d%H%M%S')}"

    payment = Payment.objects.create(
        tenant=invoice.tenant,
        invoice=invoice,
        amount=amt,
        method=method,
        reference_code=reference_code,
        is_refund=is_refund,
        is_simulated=True,
        notes=notes,
    )

    net_paid = Decimal("0.00")
    for p in Payment.objects.filter(invoice=invoice):
        net_paid += -p.amount if p.is_refund else p.amount

    if is_refund and net_paid <= Decimal("0.00"):
        invoice.status = Invoice.Status.REFUNDED
    elif net_paid >= invoice.total_amount and invoice.total_amount > Decimal("0.00"):
        invoice.status = Invoice.Status.PAID
    elif net_paid > Decimal("0.00"):
        invoice.status = Invoice.Status.PARTIALLY_PAID
    else:
        invoice.status = Invoice.Status.ISSUED

    invoice.save(update_fields=["status", "updated_at"])

    log_audit_event(
        action="PAYMENT_REFUNDED_DEMO" if is_refund else "PAYMENT_RECORDED_DEMO",
        target_model="Invoice",
        target_id=invoice.id,
        tenant=invoice.tenant,
        actor=actor,
        changes={
            "invoice_number": invoice.invoice_number,
            "amount": str(amt),
            "method": method,
            "net_paid": str(net_paid),
            "new_status": invoice.status,
            "is_simulated": True,
        },
        request=request,
    )
    return payment
