from rest_framework import serializers
from apps.communications.models import Message, Notification
from config.permissions import RoleCodes


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True, default="System")
    sender_role = serializers.CharField(source="sender.role", read_only=True, default="")
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    matter_number = serializers.CharField(source="matter.matter_number", read_only=True, default=None)

    class Meta:
        model = Message
        fields = [
            "id",
            "tenant",
            "client",
            "client_name",
            "matter",
            "matter_number",
            "appointment",
            "sender",
            "sender_name",
            "sender_role",
            "body",
            "is_internal_note",
            "created_at",
        ]
        read_only_fields = ["id", "tenant", "sender", "sender_name", "sender_role", "created_at"]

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
                raise serializers.ValidationError({field: "Must belong to the message client."})
        matter = attrs.get("matter")
        if matter and matter.is_confidential and user.role != RoleCodes.FIRM_ADMIN:
            if matter.responsible_lawyer_id != user.id and not matter.assigned_staff.filter(id=user.id).exists():
                raise serializers.ValidationError({"matter": "You cannot access this matter."})
        return attrs


class NotificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Notification
        fields = ["id", "tenant", "recipient", "title", "body", "link", "is_read", "created_at"]
        read_only_fields = ["id", "tenant", "recipient", "title", "body", "link", "created_at"]
