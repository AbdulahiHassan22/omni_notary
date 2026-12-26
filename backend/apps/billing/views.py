from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.billing.models import Invoice, Payment
from apps.billing.serializers import InvoiceSerializer, PaymentSerializer
from apps.billing.services import create_invoice_with_lines, record_payment
from config.permissions import RoleCodes
from config.viewsets import TenantScopedViewSet


class InvoiceViewSet(TenantScopedViewSet):
    queryset = (
        Invoice.objects.select_related("client", "matter", "appointment")
        .prefetch_related("lines", "payments")
        .all()
    )
    serializer_class = InvoiceSerializer
    search_fields = ["invoice_number", "client__full_name", "notes"]
    filterset_fields = ["status", "client", "matter", "appointment"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user)
        return qs

    def create(self, request, *args, **kwargs):
        if request.user.role == RoleCodes.CLIENT:
            raise PermissionDenied("Clients cannot issue invoices.")
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lines_data = serializer.validated_data.pop("lines", [])
        invoice = create_invoice_with_lines(
            tenant=request.user.tenant,
            validated_data=serializer.validated_data,
            lines_data=lines_data,
            actor=request.user,
            request=request,
        )
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        raise PermissionDenied("Invoices cannot be edited directly.")

    def perform_destroy(self, instance):
        raise PermissionDenied("Invoices cannot be deleted directly.")

    @action(detail=True, methods=["post"], url_path="payments")
    def add_payment(self, request, pk=None):
        invoice = self.get_object()
        if request.user.role == RoleCodes.CLIENT:
            if invoice.client.user_id != request.user.id:
                raise PermissionDenied("Clients may only pay their own invoices.")
            if request.data.get("is_refund"):
                raise PermissionDenied("Clients cannot issue refunds.")
        serializer = PaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = record_payment(
            invoice=invoice,
            amount=serializer.validated_data["amount"],
            method=serializer.validated_data.get("method", Payment.Method.SIMULATED_CARD),
            reference_code=serializer.validated_data.get("reference_code", ""),
            is_refund=serializer.validated_data.get("is_refund", False),
            notes=serializer.validated_data.get("notes", ""),
            actor=request.user,
            request=request,
        )
        invoice.refresh_from_db()
        return Response(
            {
                "payment": PaymentSerializer(payment).data,
                "invoice": InvoiceSerializer(invoice).data,
                "disclaimer": "SIMULATED PAYMENT — NO REAL FUNDS OR CARD NUMBERS PROCESSED.",
            },
            status=status.HTTP_201_CREATED,
        )
