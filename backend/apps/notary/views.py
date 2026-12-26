import uuid
from datetime import timedelta
from django.db import transaction
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.clients.models import Client
from apps.communications.models import Notification
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry, Service
from apps.notary.serializers import (
    AppointmentSerializer,
    CorrectiveJournalSerializer,
    NotarialActSerializer,
    NotaryJournalEntrySerializer,
    PublicBookingSerializer,
    ServiceSerializer,
)
from apps.notary.services import (
    complete_notarial_act,
    create_corrective_journal_entry,
    update_appointment_with_rules,
)
from apps.tenancy.models import Office, Tenant, User
from apps.tenancy.services import log_audit_event
from config.permissions import RoleBasedPermission, RoleCodes
from config.viewsets import TenantScopedViewSet


class ServiceViewSet(TenantScopedViewSet):
    queryset = Service.objects.all()
    serializer_class = ServiceSerializer
    search_fields = ["name", "description", "category"]
    filterset_fields = ["category", "is_active", "requires_id_verification"]

    def perform_update(self, serializer):
        if self.request.user.role not in (RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY):
            raise PermissionDenied("Only Firm Admin or Notary can edit services.")
        serializer.save()

    def perform_destroy(self, instance):
        if self.request.user.role != RoleCodes.FIRM_ADMIN:
            raise PermissionDenied("Only a Firm Admin can remove services.")
        instance.delete()

    def perform_create(self, serializer):
        if self.request.user.role not in (RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY):
            raise PermissionDenied("Only Firm Admin or Notary can create services.")
        service = serializer.save(tenant=self.request.user.tenant)
        log_audit_event(
            action="SERVICE_CREATED",
            target_model="Service",
            target_id=service.id,
            tenant=self.request.user.tenant,
            changes={"name": service.name, "base_fee": str(service.base_fee)},
            request=self.request,
        )


class AppointmentViewSet(TenantScopedViewSet):
    queryset = Appointment.objects.select_related("office", "client", "service", "assigned_staff").all()
    serializer_class = AppointmentSerializer
    search_fields = ["reference_code", "client__full_name", "service__name", "notes"]
    filterset_fields = ["status", "mode", "office", "service", "assigned_staff", "client"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        client = serializer.validated_data["client"]
        if client.tenant_id != user.tenant_id:
            raise PermissionDenied("Cross-tenant client access denied.")
        if user.role == RoleCodes.CLIENT and client.user_id != user.id:
            raise PermissionDenied("Clients can only book appointments for themselves.")
        ref = f"APT-{uuid.uuid4().hex[:6].upper()}"
        appt = serializer.save(tenant=user.tenant, reference_code=ref)
        log_audit_event(
            action="APPOINTMENT_CREATED",
            target_model="Appointment",
            target_id=appt.id,
            tenant=user.tenant,
            changes={"reference_code": ref, "status": appt.status, "client": client.full_name},
            request=self.request,
        )

    def perform_update(self, serializer):
        appointment = self.get_object()
        if self.request.user.role == RoleCodes.CLIENT:
            allowed_cancel = serializer.validated_data.get("status") == Appointment.Status.CANCELLED
            if not allowed_cancel or len(serializer.validated_data) > 1:
                raise PermissionDenied("Clients may only cancel their own appointments.")
        update_appointment_with_rules(
            appointment=appointment,
            validated_data=serializer.validated_data,
            actor=self.request.user,
            request=self.request,
        )


class PublicBookingView(APIView):
    """Public service booking endpoint (no auth required) for /public/:tenantSlug."""

    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        serializer = PublicBookingSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        tenant = Tenant.objects.filter(slug=data["tenant_slug"], is_active=True).first()
        if not tenant:
            raise ValidationError({"tenant_slug": "Active firm not found."})

        office = Office.objects.filter(id=data["office"], tenant=tenant, is_active=True).first()
        if not office:
            raise ValidationError({"office": "Active office not found for this firm."})

        service = Service.objects.filter(id=data["service"], tenant=tenant, is_active=True).first()
        if not service:
            raise ValidationError({"service": "Active service not found for this firm."})

        if data["mode"] == Appointment.Mode.REMOTE_DEMO and not tenant.jurisdiction_config.get(
            "allow_remote_notarization", True
        ):
            raise ValidationError({"mode": "Remote notarization is disabled by this firm's jurisdiction rules."})

        email = data["email"].strip().lower()
        client = Client.objects.filter(tenant=tenant, email=email).first()
        if not client:
            client = Client.objects.create(
                tenant=tenant,
                client_type=data.get("client_type", "INDIVIDUAL"),
                full_name=data["full_name"].strip(),
                business_name=data.get("business_name", ""),
                email=email,
                phone=data.get("phone", ""),
                address=data.get("address", ""),
            )

        start = data["scheduled_start"]
        end = data.get("scheduled_end") or (start + timedelta(minutes=service.duration_minutes))
        ref = f"APT-{uuid.uuid4().hex[:6].upper()}"
        appt = Appointment.objects.create(
            tenant=tenant,
            office=office,
            client=client,
            service=service,
            mode=data["mode"],
            scheduled_start=start,
            scheduled_end=end,
            status=Appointment.Status.REQUESTED,
            notes=data.get("notes", ""),
            reference_code=ref,
        )

        # Notify receptionists / firm admin
        staff = User.objects.filter(
            tenant=tenant, role__in=[RoleCodes.RECEPTIONIST, RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY]
        )
        for member in staff[:5]:
            Notification.objects.create(
                tenant=tenant,
                recipient=member,
                title="New Public Booking Request",
                body=f"{client.full_name} requested {service.name} ({ref}).",
                link="/notary",
            )

        log_audit_event(
            action="PUBLIC_APPOINTMENT_REQUESTED",
            target_model="Appointment",
            target_id=appt.id,
            tenant=tenant,
            actor=None,
            changes={"reference_code": ref, "client_email": email, "service": service.name},
            request=request,
        )
        return Response(AppointmentSerializer(appt).data, status=status.HTTP_201_CREATED)


class NotarialActViewSet(TenantScopedViewSet):
    permission_classes = TenantScopedViewSet.permission_classes + [RoleBasedPermission]
    action_roles = {
        "list": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.CLIENT},
        "retrieve": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.CLIENT},
        "create": {RoleCodes.NOTARY},
        "update": {RoleCodes.NOTARY},
        "partial_update": {RoleCodes.NOTARY},
        "destroy": set(),
        "complete": {RoleCodes.NOTARY},
    }
    queryset = NotarialAct.objects.select_related(
        "appointment", "notary", "client", "service", "journal_entry"
    ).all()
    serializer_class = NotarialActSerializer
    search_fields = ["act_type", "client__full_name", "location_text"]
    filterset_fields = ["status", "notary", "client", "appointment"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if user.role != RoleCodes.NOTARY:
            raise PermissionDenied("Only a notary may create a notarial act.")
        act = serializer.save(tenant=user.tenant, notary=serializer.validated_data.get("notary") or user)
        log_audit_event(
            action="NOTARIAL_ACT_CREATED",
            target_model="NotarialAct",
            target_id=act.id,
            tenant=user.tenant,
            changes={"act_type": act.act_type, "appointment": str(act.appointment_id)},
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        act = self.get_object()
        outcome_notes = request.data.get("outcome_notes", "")
        act, journal_entry = complete_notarial_act(
            act=act, actor=request.user, outcome_notes=outcome_notes, request=request
        )
        return Response(
            {
                "notarial_act": NotarialActSerializer(act).data,
                "journal_entry": NotaryJournalEntrySerializer(journal_entry).data,
                "disclaimer": "SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED",
            }
        )


class NotaryJournalEntryViewSet(TenantScopedViewSet):
    """
    Strictly immutable append-only ledger:
    PUT/PATCH/DELETE return 403 Forbidden.
    Corrections create a new entry referencing `previous_entry`.
    """

    permission_classes = TenantScopedViewSet.permission_classes + [RoleBasedPermission]
    action_roles = {
        "list": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.CLIENT},
        "retrieve": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.CLIENT},
        "create_correction": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY},
    }
    queryset = NotaryJournalEntry.objects.select_related("notarial_act", "previous_entry").all()
    serializer_class = NotaryJournalEntrySerializer
    search_fields = ["sequence_number", "notary_name", "client_name", "act_type", "id_check_reference"]
    filterset_fields = ["is_correction", "act_type"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(notarial_act__client__user=user)
        return qs

    def create(self, request, *args, **kwargs):
        raise PermissionDenied("Journal entries are created automatically when a notarial act is completed.")

    def update(self, request, *args, **kwargs):
        raise PermissionDenied(
            "Immutable Ledger: Completed NotaryJournalEntry records cannot be modified. "
            "Use the /correct/ endpoint to append a corrective entry."
        )

    def partial_update(self, request, *args, **kwargs):
        raise PermissionDenied(
            "Immutable Ledger: Completed NotaryJournalEntry records cannot be modified. "
            "Use the /correct/ endpoint to append a corrective entry."
        )

    def destroy(self, request, *args, **kwargs):
        raise PermissionDenied("Immutable Ledger: NotaryJournalEntry records cannot be deleted.")

    @action(detail=True, methods=["post"], url_path="correct")
    def create_correction(self, request, pk=None):
        original = self.get_object()
        serializer = CorrectiveJournalSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        correction = create_corrective_journal_entry(
            original_entry=original,
            actor=request.user,
            correction_note=serializer.validated_data["correction_note"],
            act_type=serializer.validated_data.get("act_type") or None,
            fee_charged=serializer.validated_data.get("fee_charged"),
            request=request,
        )
        return Response(NotaryJournalEntrySerializer(correction).data, status=status.HTTP_201_CREATED)
