import csv
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.clients.models import Client, ClientConsent
from apps.tenancy.models import AuditEvent, Office, Tenant, User
from apps.tenancy.serializers import (
    AuditEventSerializer,
    ClientRegisterSerializer,
    OfficeSerializer,
    OmniTokenObtainPairSerializer,
    PasswordResetDemoSerializer,
    PublicTenantSerializer,
    TenantSerializer,
    UserSerializer,
)
from apps.tenancy.services import log_audit_event
from config.middleware import get_client_ip
from config.permissions import IsFirmAdminOrPlatformAdmin, IsPlatformAdmin, RoleCodes
from config.viewsets import TenantScopedViewSet


class MetaView(APIView):
    """Public metadata endpoint advertising prototype disclaimers and brand info."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "name": "OmniNotary & Legal Services",
                "organization": "OmniTeckno / OMNIOS LLC",
                "challenge": "Challenge 17",
                "version": "1.0.0",
                "is_prototype": True,
                "disclaimer": settings.PROTOTYPE_NOTICE,
                "brand": {
                    "navy": "#0F172A",
                    "slate": "#1E293B",
                    "accent": "#2563EB",
                    "surface": "#FFFFFF",
                },
            }
        )


class LoginView(TokenObtainPairView):
    serializer_class = OmniTokenObtainPairSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        response = super().post(request, *args, **kwargs)
        if response.status_code == 200:
            user_data = response.data.get("user", {})
            user = User.objects.filter(id=user_data.get("id")).first()
            log_audit_event(
                action="AUTH_LOGIN",
                target_model="User",
                target_id=user.id if user else "",
                tenant=user.tenant if user else None,
                actor=user,
                changes={"email": user.email if user else "", "role": user.role if user else ""},
                request=request,
            )
        return response


class RegisterClientView(APIView):
    permission_classes = [AllowAny]

    @transaction.atomic
    def post(self, request):
        serializer = ClientRegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        tenant = Tenant.objects.filter(slug=data["tenant_slug"], is_active=True).first()
        if not tenant:
            raise ValidationError({"tenant_slug": "Active firm not found for this slug."})

        email = data["email"].strip().lower()
        if User.objects.filter(email=email).exists():
            raise ValidationError({"email": "An account with this email already exists."})

        if not data.get("accept_terms"):
            raise ValidationError({"accept_terms": "You must accept the terms & prototype notice."})

        parts = data["full_name"].strip().split(" ", 1)
        first_name = parts[0]
        last_name = parts[1] if len(parts) > 1 else ""

        user = User.objects.create_user(
            email=email,
            password=data["password"],
            first_name=first_name,
            last_name=last_name,
            phone=data.get("phone", ""),
            role=RoleCodes.CLIENT,
            tenant=tenant,
        )
        client = Client.objects.create(
            tenant=tenant,
            user=user,
            client_type=data.get("client_type", "INDIVIDUAL"),
            full_name=data["full_name"].strip(),
            business_name=data.get("business_name", ""),
            email=email,
            phone=data.get("phone", ""),
            address=data.get("address", ""),
            kyc_status=Client.KYCStatus.UNVERIFIED,
        )
        ip = get_client_ip(request)
        ClientConsent.objects.create(
            tenant=tenant,
            client=client,
            consent_type=ClientConsent.ConsentType.SIMULATED_ESIGN,
            ip_address=ip,
        )
        ClientConsent.objects.create(
            tenant=tenant,
            client=client,
            consent_type=ClientConsent.ConsentType.TERMS_OF_SERVICE,
            ip_address=ip,
        )
        log_audit_event(
            action="CLIENT_REGISTERED",
            target_model="Client",
            target_id=client.id,
            tenant=tenant,
            actor=user,
            changes={"email": email, "tenant": tenant.slug},
            request=request,
        )
        refresh = RefreshToken.for_user(user)
        return Response(
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": UserSerializer(user).data,
                "client_id": str(client.id),
            },
            status=status.HTTP_201_CREATED,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        data = UserSerializer(user).data
        if user.role == RoleCodes.CLIENT:
            client = getattr(user, "client_profile", None)
            data["client_id"] = str(client.id) if client else None
            data["kyc_status"] = client.kyc_status if client else None
        if user.tenant:
            data["jurisdiction_config"] = user.tenant.jurisdiction_config
            data["tax_rate"] = str(user.tenant.tax_rate)
        data["prototype_notice"] = settings.PROTOTYPE_NOTICE
        return Response(data)


class PasswordResetDemoView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = PasswordResetDemoSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"].lower()
        user = User.objects.filter(email=email).first()
        if user:
            log_audit_event(
                action="AUTH_PASSWORD_RESET_REQUESTED",
                target_model="User",
                target_id=user.id,
                tenant=user.tenant,
                actor=user,
                changes={"email": email, "simulated": True},
                request=request,
            )
        return Response(
            {
                "message": "Simulated password reset link dispatched (assessment prototype — no real email sent).",
                "is_simulated": True,
            }
        )


class PublicTenantListView(generics.ListAPIView):
    permission_classes = [AllowAny]
    serializer_class = PublicTenantSerializer
    queryset = Tenant.objects.filter(is_active=True)
    pagination_class = None


class PublicTenantDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, slug):
        tenant = Tenant.objects.filter(slug=slug, is_active=True).first()
        if not tenant:
            return Response(
                {"error": {"code": "NOT_FOUND", "message": "Firm not found.", "details": {}}},
                status=status.HTTP_404_NOT_FOUND,
            )
        from apps.notary.models import Service
        from apps.notary.serializers import ServiceSerializer

        offices = Office.objects.filter(tenant=tenant, is_active=True)
        services = Service.objects.filter(tenant=tenant, is_active=True)
        return Response(
            {
                "tenant": PublicTenantSerializer(tenant).data,
                "offices": OfficeSerializer(offices, many=True).data,
                "services": ServiceSerializer(services, many=True).data,
                "prototype_notice": settings.PROTOTYPE_NOTICE,
            }
        )


class TenantViewSet(viewsets.ModelViewSet):
    queryset = Tenant.objects.all()
    serializer_class = TenantSerializer
    search_fields = ["name", "slug", "contact_email"]
    filterset_fields = ["plan", "is_active"]

    def get_permissions(self):
        if self.action in ("create", "destroy"):
            return [IsPlatformAdmin()]
        if self.action in ("update", "partial_update"):
            return [IsFirmAdminOrPlatformAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        user = self.request.user
        if user.role == RoleCodes.PLATFORM_ADMIN:
            return Tenant.objects.all()
        if user.tenant_id:
            return Tenant.objects.filter(id=user.tenant_id)
        return Tenant.objects.none()

    def perform_create(self, serializer):
        tenant = serializer.save()
        log_audit_event(
            action="TENANT_CREATED",
            target_model="Tenant",
            target_id=tenant.id,
            tenant=tenant,
            changes={"name": tenant.name, "slug": tenant.slug, "plan": tenant.plan},
            request=self.request,
        )

    def perform_update(self, serializer):
        user = self.request.user
        instance = self.get_object()
        if user.role != RoleCodes.PLATFORM_ADMIN and instance.id != user.tenant_id:
            raise PermissionDenied("You cannot modify another firm's settings.")
        tenant = serializer.save()
        log_audit_event(
            action="TENANT_UPDATED",
            target_model="Tenant",
            target_id=tenant.id,
            tenant=tenant,
            changes={"updated_fields": list(serializer.validated_data.keys())},
            request=self.request,
        )


class OfficeViewSet(TenantScopedViewSet):
    block_platform_admin = False
    queryset = Office.objects.select_related("tenant").all()
    serializer_class = OfficeSerializer
    search_fields = ["name", "city", "address"]
    filterset_fields = ["is_active", "city", "tenant"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsFirmAdminOrPlatformAdmin()]
        return [IsAuthenticated()]

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == RoleCodes.PLATFORM_ADMIN:
            tenant_id = self.request.data.get("tenant")
            if not tenant_id:
                raise ValidationError({"tenant": "Platform admin must specify a tenant ID."})
            tenant = Tenant.objects.filter(id=tenant_id).first()
            if not tenant:
                raise ValidationError({"tenant": "Tenant not found."})
            office = serializer.save(tenant=tenant)
        else:
            office = serializer.save(tenant=user.tenant)
        log_audit_event(
            action="OFFICE_CREATED",
            target_model="Office",
            target_id=office.id,
            tenant=office.tenant,
            changes={"name": office.name, "city": office.city},
            request=self.request,
        )


class UserViewSet(TenantScopedViewSet):
    block_platform_admin = False
    queryset = User.objects.select_related("tenant", "office").all()
    serializer_class = UserSerializer
    search_fields = ["email", "first_name", "last_name", "phone"]
    filterset_fields = ["role", "is_active", "office", "tenant"]

    def get_permissions(self):
        if self.action in ("create", "update", "partial_update", "destroy"):
            return [IsFirmAdminOrPlatformAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(id=user.id)
        return qs

    def perform_create(self, serializer):
        user = self.request.user
        requested_role = serializer.validated_data.get("role", RoleCodes.RECEPTIONIST)
        tenant = serializer.validated_data.get("tenant") if user.role == RoleCodes.PLATFORM_ADMIN else user.tenant
        office = serializer.validated_data.get("office")
        if office and office.tenant_id != getattr(tenant, "id", None):
            raise ValidationError({"office": "Office must belong to the user's firm."})
        if user.role != RoleCodes.PLATFORM_ADMIN:
            if requested_role == RoleCodes.PLATFORM_ADMIN:
                raise PermissionDenied("Firm admins cannot create Platform Admin accounts.")
            created = serializer.save(tenant=user.tenant)
        else:
            created = serializer.save()
        log_audit_event(
            action="USER_CREATED",
            target_model="User",
            target_id=created.id,
            tenant=created.tenant,
            changes={"email": created.email, "role": created.role},
            request=self.request,
        )

    def perform_update(self, serializer):
        actor = self.request.user
        if actor.role != RoleCodes.PLATFORM_ADMIN:
            if serializer.validated_data.get("role") == RoleCodes.PLATFORM_ADMIN:
                raise PermissionDenied("Firm admins cannot grant Platform Admin privileges.")
            if "tenant" in serializer.validated_data and serializer.validated_data["tenant"] != actor.tenant:
                raise PermissionDenied("Firm admins cannot move users to another firm.")
        office = serializer.validated_data.get("office")
        tenant = serializer.validated_data.get("tenant", serializer.instance.tenant)
        if office and office.tenant_id != getattr(tenant, "id", None):
            raise ValidationError({"office": "Office must belong to the user's firm."})
        serializer.save()


class AuditEventViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AuditEvent.objects.select_related("tenant", "actor").all()
    serializer_class = AuditEventSerializer
    search_fields = ["action", "actor_email", "target_model", "target_id"]
    filterset_fields = ["action", "target_model", "tenant"]

    def get_permissions(self):
        return [IsFirmAdminOrPlatformAdmin()]

    def get_queryset(self):
        user = self.request.user
        if user.role == RoleCodes.PLATFORM_ADMIN:
            qs = AuditEvent.objects.select_related("tenant", "actor").all()
            tenant_param = self.request.query_params.get("tenant")
            if tenant_param:
                qs = qs.filter(tenant_id=tenant_param)
            return qs
        return AuditEvent.objects.select_related("tenant", "actor").filter(tenant=user.tenant)

    @action(detail=False, methods=["get"], url_path="export")
    def export_csv(self, request):
        qs = self.filter_queryset(self.get_queryset())[:2000]
        response = HttpResponse(content_type="text/csv")
        response["Content-Disposition"] = 'attachment; filename="omninotary_audit_events.csv"'
        writer = csv.writer(response)
        writer.writerow(["Timestamp", "Tenant", "Actor", "Action", "Target Model", "Target ID", "IP Address"])
        for ev in qs:
            writer.writerow(
                [
                    ev.timestamp.isoformat(),
                    ev.tenant.name if ev.tenant else "Platform",
                    ev.actor_email,
                    ev.action,
                    ev.target_model,
                    ev.target_id,
                    ev.ip_address or "",
                ]
            )
        return response
