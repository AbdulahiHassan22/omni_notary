from rest_framework import status
from django.http import FileResponse
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.clients.models import Client, ClientConsent, IdentityCheck
from apps.clients.serializers import (
    ClientConsentSerializer,
    ClientSerializer,
    IdentityCheckReviewSerializer,
    IdentityCheckSerializer,
)
from apps.clients.services import review_identity_check
from apps.tenancy.services import log_audit_event
from config.middleware import get_client_ip
from config.permissions import RoleBasedPermission, RoleCodes
from config.viewsets import TenantScopedViewSet


class ClientViewSet(TenantScopedViewSet):
    queryset = Client.objects.prefetch_related("consents", "identity_checks").all()
    serializer_class = ClientSerializer
    search_fields = ["full_name", "business_name", "email", "phone"]
    filterset_fields = ["client_type", "kyc_status"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(user=user)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            raise PermissionDenied("Clients cannot create other client profiles.")
        client = serializer.save(tenant=user.tenant)
        log_audit_event(
            action="CLIENT_CREATED",
            target_model="Client",
            target_id=client.id,
            tenant=user.tenant,
            changes={"full_name": client.full_name, "email": client.email},
            request=self.request,
        )

    @action(detail=True, methods=["post"], url_path="consents")
    def add_consent(self, request, pk=None):
        client = self.get_object()
        consent_type = request.data.get("consent_type")
        if consent_type not in dict(ClientConsent.ConsentType.choices):
            raise ValidationError({"consent_type": "Invalid consent type."})
        consent = ClientConsent.objects.create(
            tenant=client.tenant,
            client=client,
            consent_type=consent_type,
            ip_address=get_client_ip(request),
            policy_version=request.data.get("policy_version", "1.0-prototype"),
        )
        log_audit_event(
            action="CLIENT_CONSENT_RECORDED",
            target_model="ClientConsent",
            target_id=consent.id,
            tenant=client.tenant,
            changes={"client": str(client.id), "consent_type": consent_type},
            request=request,
        )
        return Response(ClientConsentSerializer(consent).data, status=status.HTTP_201_CREATED)


class IdentityCheckViewSet(TenantScopedViewSet):
    permission_classes = TenantScopedViewSet.permission_classes + [RoleBasedPermission]
    action_roles = {
        "list": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.LAWYER, RoleCodes.CLIENT},
        "retrieve": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.LAWYER, RoleCodes.CLIENT},
        "review": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.LAWYER},
        "evidence": {RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.LAWYER, RoleCodes.CLIENT},
    }
    queryset = IdentityCheck.objects.select_related("client", "reviewed_by").all()
    serializer_class = IdentityCheckSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    search_fields = ["client__full_name", "document_number_masked", "document_type"]
    filterset_fields = ["status", "document_type", "client"]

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
            raise PermissionDenied("Clients can only submit identity checks for their own profile.")
        check = serializer.save(tenant=user.tenant, status=IdentityCheck.Status.PENDING, is_simulated=True)
        if client.kyc_status in (Client.KYCStatus.UNVERIFIED, Client.KYCStatus.REJECTED, Client.KYCStatus.EXPIRED):
            client.kyc_status = Client.KYCStatus.PENDING
            client.save(update_fields=["kyc_status", "updated_at"])
        log_audit_event(
            action="IDENTITY_CHECK_SUBMITTED",
            target_model="IdentityCheck",
            target_id=check.id,
            tenant=user.tenant,
            changes={"client": str(client.id), "document_type": check.document_type, "is_simulated": True},
            request=self.request,
        )

    def perform_update(self, serializer):
        raise PermissionDenied("Identity submissions cannot be edited; submit a new check.")

    def perform_destroy(self, instance):
        raise PermissionDenied("Identity submissions cannot be deleted.")

    @action(detail=True, methods=["post"], url_path="review")
    def review(self, request, pk=None):
        identity_check = self.get_object()
        serializer = IdentityCheckReviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = review_identity_check(
            identity_check=identity_check,
            reviewer=request.user,
            decision=serializer.validated_data["decision"],
            rejection_reason=serializer.validated_data.get("rejection_reason", ""),
            valid_days=serializer.validated_data.get("valid_days", 365),
            request=request,
        )
        return Response(IdentityCheckSerializer(updated, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="evidence")
    def evidence(self, request, pk=None):
        check = self.get_object()
        if not check.evidence_file:
            raise NotFound("Identity evidence not found.")
        log_audit_event(
            action="IDENTITY_EVIDENCE_DOWNLOADED",
            target_model="IdentityCheck",
            target_id=check.id,
            tenant=check.tenant,
            request=request,
        )
        return FileResponse(check.evidence_file.open("rb"), as_attachment=True)
