import csv
from decimal import Decimal
from django.db.models import Count, Sum
from django.http import HttpResponse
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.billing.models import Invoice, Payment
from apps.clients.models import Client, IdentityCheck
from apps.legal.models import Deadline, LegalMatter, MatterTask
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry
from apps.tenancy.models import AuditEvent, Office, Tenant, User
from config.permissions import RoleBasedPermission, RoleCodes


class ReportsOverviewView(APIView):
    permission_classes = [IsAuthenticated, RoleBasedPermission]
    allowed_roles = {RoleCodes.PLATFORM_ADMIN, RoleCodes.FIRM_ADMIN}

    def get(self, request):
        user = request.user
        # Platform admin receives aggregated, privacy-safe platform metrics only
        if user.role == RoleCodes.PLATFORM_ADMIN:
            tenants = Tenant.objects.all()
            return Response(
                {
                    "scope": "PLATFORM",
                    "kpis": {
                        "total_tenants": tenants.count(),
                        "active_tenants": tenants.filter(is_active=True).count(),
                        "total_offices": Office.objects.count(),
                        "total_users": User.objects.count(),
                        "total_audit_events": AuditEvent.objects.count(),
                    },
                    "tenants_by_plan": list(tenants.values("plan").annotate(count=Count("id"))),
                    "note": "Private client records, identity files, and legal matters are strictly excluded for PLATFORM_ADMIN.",
                }
            )

        tenant = user.tenant
        if not tenant:
            raise PermissionDenied("Tenant context required.")

        now = timezone.now()
        today = now.date()

        appointments_qs = Appointment.objects.filter(tenant=tenant)
        id_checks_qs = IdentityCheck.objects.filter(tenant=tenant)
        matters_qs = LegalMatter.objects.filter(tenant=tenant)
        tasks_qs = MatterTask.objects.filter(tenant=tenant)
        journal_qs = NotaryJournalEntry.objects.filter(tenant=tenant)
        invoices_qs = Invoice.objects.filter(tenant=tenant)
        payments_qs = Payment.objects.filter(tenant=tenant, is_refund=False)
        deadlines_qs = Deadline.objects.filter(tenant=tenant, is_completed=False)

        total_revenue = payments_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
        outstanding = invoices_qs.exclude(status__in=[Invoice.Status.PAID, Invoice.Status.VOID, Invoice.Status.REFUNDED]).aggregate(
            total=Sum("total_amount")
        )["total"] or Decimal("0.00")

        return Response(
            {
                "scope": "TENANT",
                "tenant_name": tenant.name,
                "kpis": {
                    "total_clients": Client.objects.filter(tenant=tenant).count(),
                    "appointments_total": appointments_qs.count(),
                    "appointments_pending": appointments_qs.filter(status=Appointment.Status.REQUESTED).count(),
                    "appointments_confirmed": appointments_qs.filter(status=Appointment.Status.CONFIRMED).count(),
                    "pending_id_checks": id_checks_qs.filter(status=IdentityCheck.Status.PENDING).count(),
                    "active_matters": matters_qs.filter(
                        status__in=[LegalMatter.Status.ACTIVE, LegalMatter.Status.CONFLICT_CHECK, LegalMatter.Status.REVIEW]
                    ).count(),
                    "overdue_tasks": tasks_qs.exclude(status=MatterTask.Status.DONE).filter(due_date__lt=today).count(),
                    "upcoming_deadlines": deadlines_qs.filter(due_at__gte=now).count(),
                    "notarial_volume": journal_qs.filter(is_correction=False).count(),
                    "revenue_collected": str(total_revenue.quantize(Decimal("0.01"))),
                    "invoices_outstanding": str(outstanding.quantize(Decimal("0.01"))),
                },
                "appointments_by_status": list(
                    appointments_qs.values("status").annotate(count=Count("id")).order_by("status")
                ),
                "matters_by_status": list(
                    matters_qs.values("status").annotate(count=Count("id")).order_by("status")
                ),
                "notarial_by_type": list(
                    journal_qs.values("act_type").annotate(count=Count("id")).order_by("-count")
                ),
                "invoices_by_status": list(
                    invoices_qs.values("status").annotate(count=Count("id")).order_by("status")
                ),
            }
        )


class ReportsExportView(APIView):
    permission_classes = [IsAuthenticated, RoleBasedPermission]
    allowed_roles = {RoleCodes.FIRM_ADMIN}

    def get(self, request):
        user = request.user
        if user.role == RoleCodes.PLATFORM_ADMIN:
            raise PermissionDenied("Platform admins cannot export tenant-private operational reports.")
        if user.role == RoleCodes.CLIENT:
            raise PermissionDenied("Clients cannot export firm reports.")

        report_type = request.query_params.get("type", "notarial").lower()
        tenant = user.tenant

        if report_type == "financial":
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="omninotary_financial_report.csv"'
            writer = csv.writer(response)
            writer.writerow(["Invoice #", "Client", "Status", "Subtotal", "Discount", "Tax", "Total", "Due Date"])
            for inv in Invoice.objects.select_related("client").filter(tenant=tenant):
                writer.writerow(
                    [
                        inv.invoice_number,
                        inv.client.full_name,
                        inv.status,
                        inv.subtotal,
                        inv.discount_amount,
                        inv.tax_amount,
                        inv.total_amount,
                        inv.due_date or "",
                    ]
                )
            return response

        if report_type == "matters":
            response = HttpResponse(content_type="text/csv")
            response["Content-Disposition"] = 'attachment; filename="omninotary_matters_report.csv"'
            writer = csv.writer(response)
            writer.writerow(["Matter #", "Title", "Category", "Client", "Lawyer", "Status", "Confidential"])
            for m in LegalMatter.objects.select_related("client", "responsible_lawyer").filter(tenant=tenant):
                if m.is_confidential and user.role != RoleCodes.FIRM_ADMIN and m.responsible_lawyer_id != user.id:
                    continue
                writer.writerow(
                    [
                        m.matter_number,
                        m.title,
                        m.category,
                        m.client.full_name,
                        m.responsible_lawyer.full_name if m.responsible_lawyer else "",
                        m.status,
                        m.is_confidential,
                    ]
                )
            return response

        # Default: notarial journal report
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="omninotary_journal_report.csv"'
        writer = csv.writer(response)
        writer.writerow(["Sequence #", "Recorded At", "Notary", "Client", "Act Type", "ID Check Ref", "Fee", "Correction?"])
        for entry in NotaryJournalEntry.objects.filter(tenant=tenant):
            writer.writerow(
                [
                    entry.sequence_number,
                    entry.recorded_at.isoformat(),
                    entry.notary_name,
                    entry.client_name,
                    entry.act_type,
                    entry.id_check_reference,
                    entry.fee_charged,
                    entry.is_correction,
                ]
            )
        return response
