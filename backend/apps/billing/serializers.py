from decimal import Decimal
from rest_framework import serializers
from apps.billing.models import Invoice, InvoiceLine, Payment


class InvoiceLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceLine
        fields = ["id", "description", "quantity", "unit_price", "line_total"]
        read_only_fields = ["id", "line_total"]


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = [
            "id",
            "invoice",
            "amount",
            "method",
            "reference_code",
            "is_refund",
            "is_simulated",
            "paid_at",
            "notes",
        ]
        read_only_fields = ["id", "invoice", "is_simulated", "paid_at"]


class InvoiceSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    matter_number = serializers.CharField(source="matter.matter_number", read_only=True, default=None)
    lines = InvoiceLineSerializer(many=True, required=False)
    payments = PaymentSerializer(many=True, read_only=True)
    amount_paid = serializers.SerializerMethodField()
    balance_due = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = [
            "id",
            "tenant",
            "invoice_number",
            "client",
            "client_name",
            "matter",
            "matter_number",
            "appointment",
            "status",
            "subtotal",
            "discount_amount",
            "tax_amount",
            "total_amount",
            "amount_paid",
            "balance_due",
            "due_date",
            "notes",
            "lines",
            "payments",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "tenant",
            "invoice_number",
            "subtotal",
            "tax_amount",
            "total_amount",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        user = self.context["request"].user
        client = attrs.get("client")
        for field in ("client", "matter", "appointment"):
            obj = attrs.get(field)
            if obj and obj.tenant_id != user.tenant_id:
                raise serializers.ValidationError({field: "Must belong to your firm."})
        for field in ("matter", "appointment"):
            obj = attrs.get(field)
            if obj and client and obj.client_id != client.id:
                raise serializers.ValidationError({field: "Must belong to the invoice client."})
        if attrs.get("status", Invoice.Status.ISSUED) not in (Invoice.Status.ISSUED, Invoice.Status.DRAFT):
            raise serializers.ValidationError({"status": "New invoices must be draft or issued."})
        if attrs.get("discount_amount", Decimal("0")) < 0:
            raise serializers.ValidationError({"discount_amount": "Discount cannot be negative."})
        for line in attrs.get("lines", []):
            if line.get("quantity", 1) <= 0 or line.get("unit_price", 0) < 0:
                raise serializers.ValidationError({"lines": "Quantity must be positive and price cannot be negative."})
        return attrs

    def get_amount_paid(self, obj):
        total = Decimal("0.00")
        for p in obj.payments.all():
            total += -p.amount if p.is_refund else p.amount
        return str(total.quantize(Decimal("0.01")))

    def get_balance_due(self, obj):
        paid = Decimal(self.get_amount_paid(obj))
        due = max(obj.total_amount - paid, Decimal("0.00"))
        return str(due.quantize(Decimal("0.01")))
