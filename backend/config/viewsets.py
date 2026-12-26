from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied

from config.permissions import IsNotPlatformAdmin, IsTenantMember, RoleCodes


class TenantScopedViewSet(viewsets.ModelViewSet):
    """
    Base ViewSet enforcing strict multi-tenant isolation and Platform Admin Privacy Rule:
    - Blocks PLATFORM_ADMIN on tenant-private endpoints by default (override `block_platform_admin = False`
      only for non-private endpoints like AuditEvent/Office/User management).
    - Filters every queryset by `request.user.tenant`.
    - Injects `tenant=request.user.tenant` on create/save.
    """

    block_platform_admin = True
    tenant_field = "tenant"
    permission_classes = [IsTenantMember, IsNotPlatformAdmin]

    def get_permissions(self):
        perms = super().get_permissions()
        if not self.block_platform_admin:
            perms = [p for p in perms if not isinstance(p, (IsNotPlatformAdmin, IsTenantMember))]
        return perms

    def get_tenant(self):
        user = self.request.user
        if not user or not user.is_authenticated:
            raise PermissionDenied("Authentication required.")
        if self.block_platform_admin and user.role == RoleCodes.PLATFORM_ADMIN:
            raise PermissionDenied(
                "Privacy restriction: Platform administrators cannot access tenant-private data."
            )
        return user.tenant

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if not user or not user.is_authenticated:
            return qs.none()
        if user.role == RoleCodes.PLATFORM_ADMIN:
            if self.block_platform_admin:
                raise PermissionDenied(
                    "Privacy restriction: Platform administrators cannot access tenant-private data."
                )
            tenant_param = self.request.query_params.get("tenant")
            if tenant_param:
                return qs.filter(**{f"{self.tenant_field}_id": tenant_param})
            return qs
        if user.tenant_id is None:
            return qs.none()
        return qs.filter(**{self.tenant_field: user.tenant})

    def perform_create(self, serializer):
        user = self.request.user
        if user.role == RoleCodes.PLATFORM_ADMIN:
            if self.block_platform_admin:
                raise PermissionDenied(
                    "Privacy restriction: Platform administrators cannot create tenant-private records."
                )
            serializer.save()
            return
        serializer.save(**{self.tenant_field: user.tenant})

    def perform_update(self, serializer):
        user = self.request.user
        if user.role == RoleCodes.PLATFORM_ADMIN and self.block_platform_admin:
            raise PermissionDenied(
                "Privacy restriction: Platform administrators cannot modify tenant-private records."
            )
        serializer.save()
