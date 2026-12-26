from rest_framework.permissions import BasePermission


class RoleCodes:
    PLATFORM_ADMIN = "PLATFORM_ADMIN"
    FIRM_ADMIN = "FIRM_ADMIN"
    NOTARY = "NOTARY"
    LAWYER = "LAWYER"
    RECEPTIONIST = "RECEPTIONIST"
    CLIENT = "CLIENT"

    STAFF_ROLES = {FIRM_ADMIN, NOTARY, LAWYER, RECEPTIONIST}
    ALL = {PLATFORM_ADMIN, FIRM_ADMIN, NOTARY, LAWYER, RECEPTIONIST, CLIENT}


def has_role(user, *roles):
    return bool(user and user.is_authenticated and user.role in roles)


class IsPlatformAdmin(BasePermission):
    message = "Platform administrator privileges required."

    def has_permission(self, request, view):
        return has_role(request.user, RoleCodes.PLATFORM_ADMIN)


class IsNotPlatformAdmin(BasePermission):
    """
    Platform Administrator Privacy Rule:
    PLATFORM_ADMIN users manage tenants, plans, global settings, and system audit logs,
    but are strictly blocked from viewing private client profiles, identity documents,
    legal matter files, or private messages.
    """

    message = (
        "Privacy restriction: Platform administrators cannot access tenant-private "
        "client records, identity documents, legal matters, or messages."
    )

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        return user.role != RoleCodes.PLATFORM_ADMIN


class IsTenantMember(BasePermission):
    message = "Authenticated tenant membership is required."

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        if user.role == RoleCodes.PLATFORM_ADMIN:
            return False
        return user.tenant_id is not None


class IsFirmAdmin(BasePermission):
    message = "Firm administrator privileges required."

    def has_permission(self, request, view):
        return has_role(request.user, RoleCodes.FIRM_ADMIN)


class IsFirmAdminOrPlatformAdmin(BasePermission):
    message = "Firm or platform administrator privileges required."

    def has_permission(self, request, view):
        return has_role(request.user, RoleCodes.FIRM_ADMIN, RoleCodes.PLATFORM_ADMIN)


class IsStaffMember(BasePermission):
    message = "Tenant staff privileges required."

    def has_permission(self, request, view):
        return has_role(request.user, *RoleCodes.STAFF_ROLES)


class IsNotary(BasePermission):
    message = "Notary role required."

    def has_permission(self, request, view):
        return has_role(request.user, RoleCodes.NOTARY)


class IsLawyerOrFirmAdmin(BasePermission):
    message = "Lawyer or firm administrator role required."

    def has_permission(self, request, view):
        return has_role(request.user, RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN)


class IsStaffOrReadOwn(BasePermission):
    """Allows staff full access within tenant; clients may only read (queryset scopes to own)."""

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated or user.role == RoleCodes.PLATFORM_ADMIN:
            return False
        if user.tenant_id is None:
            return False
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return user.role in RoleCodes.STAFF_ROLES


class RoleBasedPermission(BasePermission):
    """
    Declarative helper for ViewSets defining `allowed_roles` or `action_roles` dicts.
    """

    def has_permission(self, request, view):
        user = request.user
        if not user or not user.is_authenticated:
            return False
        action = getattr(view, "action", None)
        action_roles = getattr(view, "action_roles", None)
        if action_roles and action in action_roles:
            return user.role in action_roles[action]
        allowed_roles = getattr(view, "allowed_roles", None)
        if allowed_roles is not None:
            return user.role in allowed_roles
        return True
