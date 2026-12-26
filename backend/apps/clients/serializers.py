from rest_framework import serializers
from apps.clients.models import Client, ClientConsent, IdentityCheck
from config.permissions import RoleCodes


class ClientConsentSerializer(serializers.ModelSerializer):
    class Meta:
        model = ClientConsent
        fields = [
            "id",
            "tenant",
            "client",
            "consent_type",
            "accepted_at",
            "ip_address",
            "policy_version",
        ]
        read_only_fields = ["id", "tenant", "accepted_at", "ip_address"]


class IdentityCheckSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    reviewed_by_name = serializers.CharField(source="reviewed_by.full_name", read_only=True, default=None)
    evidence_url = serializers.SerializerMethodField()
    evidence_file = serializers.FileField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = IdentityCheck
        fields = [
            "id",
            "tenant",
            "client",
            "client_name",
            "document_type",
            "document_number_masked",
            "evidence_file",
            "evidence_url",
            "status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "expires_at",
            "rejection_reason",
            "is_simulated",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "tenant",
            "client_name",
            "status",
            "reviewed_by",
            "reviewed_by_name",
            "reviewed_at",
            "expires_at",
            "rejection_reason",
            "is_simulated",
            "created_at",
            "updated_at",
        ]

    def get_evidence_url(self, obj):
        return f"/api/v1/identity-checks/{obj.pk}/evidence/" if obj.evidence_file else None


class IdentityCheckReviewSerializer(serializers.Serializer):
    decision = serializers.ChoiceField(choices=["APPROVED", "REJECTED"])
    rejection_reason = serializers.CharField(required=False, allow_blank=True, default="")
    valid_days = serializers.IntegerField(required=False, min_value=1, max_value=1825, default=365)


class ClientSerializer(serializers.ModelSerializer):
    consents = ClientConsentSerializer(many=True, read_only=True)
    latest_id_check = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            "id",
            "tenant",
            "user",
            "client_type",
            "full_name",
            "business_name",
            "email",
            "phone",
            "address",
            "kyc_status",
            "notes",
            "consents",
            "latest_id_check",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "kyc_status", "created_at", "updated_at"]

    def get_latest_id_check(self, obj):
        check = obj.identity_checks.order_by("-created_at").first()
        if not check:
            return None
        return {
            "id": str(check.id),
            "document_type": check.document_type,
            "document_number_masked": check.document_number_masked,
            "status": check.status,
            "expires_at": check.expires_at,
        }

    def validate_user(self, linked_user):
        actor = self.context["request"].user
        if actor.role == RoleCodes.CLIENT:
            raise serializers.ValidationError("Clients cannot change account links.")
        if linked_user and linked_user.tenant_id != actor.tenant_id:
            raise serializers.ValidationError("User must belong to your firm.")
        return linked_user
