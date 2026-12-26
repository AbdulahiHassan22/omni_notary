from rest_framework import serializers
from apps.documents.models import Approval, Document, DocumentVersion, SignatureRecord, Template
from config.permissions import RoleCodes


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Template
        fields = [
            "id",
            "tenant",
            "name",
            "category",
            "body_html",
            "schema_fields",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "created_at", "updated_at"]


class SignatureRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = SignatureRecord
        fields = [
            "id",
            "document_version",
            "signer_name",
            "signer_role",
            "signature_type",
            "signed_at",
            "verification_hash",
            "is_simulated",
            "disclaimer",
        ]
        read_only_fields = fields


class DocumentVersionSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default=None)
    signatures = SignatureRecordSerializer(many=True, read_only=True)
    document_title = serializers.CharField(source="document.title", read_only=True)

    class Meta:
        model = DocumentVersion
        fields = [
            "id",
            "document",
            "document_title",
            "version_number",
            "original_filename",
            "content_type",
            "file_size",
            "checksum_sha256",
            "created_by",
            "created_by_name",
            "change_note",
            "signatures",
            "created_at",
        ]
        read_only_fields = fields


class ApprovalSerializer(serializers.ModelSerializer):
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True, default=None)
    approver_name = serializers.CharField(source="approver.full_name", read_only=True, default=None)

    class Meta:
        model = Approval
        fields = [
            "id",
            "document",
            "matter",
            "requested_by",
            "requested_by_name",
            "approver",
            "approver_name",
            "status",
            "comments",
            "decided_at",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]


class DocumentSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True, default=None)
    matter_number = serializers.CharField(source="matter.matter_number", read_only=True, default=None)
    uploaded_by_name = serializers.CharField(source="uploaded_by.full_name", read_only=True, default=None)
    latest_version = serializers.SerializerMethodField()
    version_count = serializers.IntegerField(source="versions.count", read_only=True)
    approvals = ApprovalSerializer(many=True, read_only=True)

    class Meta:
        model = Document
        fields = [
            "id",
            "tenant",
            "title",
            "category",
            "client",
            "client_name",
            "matter",
            "matter_number",
            "appointment",
            "tags",
            "is_restricted",
            "uploaded_by",
            "uploaded_by_name",
            "latest_version",
            "version_count",
            "approvals",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "uploaded_by", "created_at", "updated_at"]

    def get_latest_version(self, obj):
        ver = obj.versions.order_by("-version_number").first()
        if not ver:
            return None
        return DocumentVersionSerializer(ver).data

    def validate(self, attrs):
        user = self.context["request"].user
        client = attrs.get("client", getattr(self.instance, "client", None))
        matter = attrs.get("matter", getattr(self.instance, "matter", None))
        appointment = attrs.get("appointment", getattr(self.instance, "appointment", None))
        for field, obj in (("client", client), ("matter", matter), ("appointment", appointment)):
            if obj and obj.tenant_id != user.tenant_id:
                raise serializers.ValidationError({field: "Must belong to your firm."})
        if matter and matter.is_confidential and user.role != RoleCodes.FIRM_ADMIN:
            if matter.responsible_lawyer_id != user.id and not matter.assigned_staff.filter(id=user.id).exists():
                raise serializers.ValidationError({"matter": "You cannot access this matter."})
        if matter and client and matter.client_id != client.id:
            raise serializers.ValidationError({"client": "Client must match the matter."})
        if appointment and client and appointment.client_id != client.id:
            raise serializers.ValidationError({"client": "Client must match the appointment."})
        if user.role == RoleCodes.CLIENT:
            if not client or client.user_id != user.id:
                raise serializers.ValidationError({"client": "Clients may upload only to their own profile."})
            if matter and matter.client_id != client.id:
                raise serializers.ValidationError({"matter": "You cannot access this matter."})
            if appointment and appointment.client_id != client.id:
                raise serializers.ValidationError({"appointment": "You cannot access this appointment."})
        return attrs
