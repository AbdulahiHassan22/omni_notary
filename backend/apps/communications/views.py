from django.db.models import Q
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.communications.models import Message, Notification
from apps.communications.serializers import MessageSerializer, NotificationSerializer
from apps.tenancy.services import log_audit_event
from config.permissions import RoleCodes
from config.viewsets import TenantScopedViewSet


class MessageViewSet(TenantScopedViewSet):
    queryset = Message.objects.select_related("client", "matter", "appointment", "sender").all()
    serializer_class = MessageSerializer
    search_fields = ["body", "client__full_name", "sender__email"]
    filterset_fields = ["client", "matter", "appointment", "is_internal_note"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user, is_internal_note=False).exclude(matter__is_confidential=True)
        if user.role == RoleCodes.FIRM_ADMIN:
            return qs
        return qs.filter(
            Q(matter__isnull=True) | Q(matter__is_confidential=False)
            | Q(matter__responsible_lawyer=user) | Q(matter__assigned_staff=user)
        ).distinct()

    def perform_create(self, serializer):
        user = self.request.user
        client = serializer.validated_data["client"]
        if client.tenant_id != user.tenant_id:
            raise PermissionDenied("Cross-tenant messaging denied.")
        is_internal = serializer.validated_data.get("is_internal_note", False)
        if user.role == RoleCodes.CLIENT:
            if client.user_id != user.id:
                raise PermissionDenied("Clients can only message within their own thread.")
            is_internal = False
        msg = serializer.save(tenant=user.tenant, sender=user, is_internal_note=is_internal)
        if not is_internal and user.role != RoleCodes.CLIENT and client.user:
            Notification.objects.create(
                tenant=user.tenant,
                recipient=client.user,
                title=f"New Message from {user.full_name}",
                body=msg.body[:140],
                link="/client",
            )
        log_audit_event(
            action="MESSAGE_SENT",
            target_model="Message",
            target_id=msg.id,
            tenant=user.tenant,
            changes={"client": str(client.id), "is_internal_note": is_internal},
            request=self.request,
        )

    def perform_update(self, serializer):
        raise PermissionDenied("Messages cannot be edited.")

    def perform_destroy(self, instance):
        raise PermissionDenied("Messages cannot be deleted.")


class NotificationViewSet(TenantScopedViewSet):
    queryset = Notification.objects.all()
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read"]

    def get_queryset(self):
        qs = super().get_queryset()
        return qs.filter(recipient=self.request.user)

    @action(detail=True, methods=["patch", "post"], url_path="read")
    def mark_read(self, request, pk=None):
        notif = self.get_object()
        notif.is_read = True
        notif.save(update_fields=["is_read", "updated_at"])
        return Response(NotificationSerializer(notif).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def mark_all_read(self, request):
        self.get_queryset().update(is_read=True)
        return Response({"status": "ok"})
