from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

from apps.tenancy.models import AuditEvent, Office, Tenant, User


class TenantSerializer(serializers.ModelSerializer):
    office_count = serializers.IntegerField(source="tenancy_office_set.count", read_only=True)
    user_count = serializers.IntegerField(source="users.count", read_only=True)

    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "plan",
            "is_active",
            "jurisdiction_config",
            "tax_rate",
            "contact_email",
            "phone",
            "website",
            "tagline",
            "office_count",
            "user_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at", "office_count", "user_count"]


class PublicTenantSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tenant
        fields = [
            "id",
            "name",
            "slug",
            "jurisdiction_config",
            "tax_rate",
            "contact_email",
            "phone",
            "website",
            "tagline",
        ]


class OfficeSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source="tenant.name", read_only=True)

    class Meta:
        model = Office
        fields = [
            "id",
            "tenant",
            "tenant_name",
            "name",
            "address",
            "city",
            "timezone",
            "phone",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "tenant_name", "created_at", "updated_at"]


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    tenant_name = serializers.CharField(source="tenant.name", read_only=True, default=None)
    tenant_slug = serializers.CharField(source="tenant.slug", read_only=True, default=None)
    office_name = serializers.CharField(source="office.name", read_only=True, default=None)
    password = serializers.CharField(write_only=True, required=False, min_length=8)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "first_name",
            "last_name",
            "full_name",
            "role",
            "phone",
            "title",
            "tenant",
            "tenant_name",
            "tenant_slug",
            "office",
            "office_name",
            "is_active",
            "password",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "full_name", "tenant_name", "tenant_slug", "office_name", "created_at", "updated_at"]

    def create(self, validated_data):
        password = validated_data.pop("password", None) or "DemoPass123!"
        email = validated_data["email"].lower()
        validated_data["email"] = email
        validated_data["username"] = email
        user = User(**validated_data)
        user.set_password(password)
        user.save()
        return user

    def update(self, instance, validated_data):
        password = validated_data.pop("password", None)
        for attr, val in validated_data.items():
            setattr(instance, attr, val)
        if password:
            instance.set_password(password)
        instance.save()
        return instance


class AuditEventSerializer(serializers.ModelSerializer):
    tenant_name = serializers.CharField(source="tenant.name", read_only=True, default="Platform")

    class Meta:
        model = AuditEvent
        fields = [
            "id",
            "tenant",
            "tenant_name",
            "actor",
            "actor_email",
            "action",
            "target_model",
            "target_id",
            "changes",
            "ip_address",
            "timestamp",
        ]
        read_only_fields = fields


class OmniTokenObtainPairSerializer(TokenObtainPairSerializer):
    username_field = User.EMAIL_FIELD
    username = serializers.CharField(required=False, write_only=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields[self.username_field].required = False

    def validate(self, attrs):
        identifier = attrs.get(self.username_field) or attrs.get("username")
        if not identifier:
            raise serializers.ValidationError(
                {self.username_field: ["This field is required."]}
            )
        attrs[self.username_field] = identifier.strip().lower()
        attrs.pop("username", None)
        data = super().validate(attrs)
        data["user"] = UserSerializer(self.user).data
        return data


class ClientRegisterSerializer(serializers.Serializer):
    tenant_slug = serializers.SlugField()
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, min_length=8)
    full_name = serializers.CharField(max_length=200)
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    client_type = serializers.ChoiceField(choices=["INDIVIDUAL", "BUSINESS"], default="INDIVIDUAL")
    business_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    accept_terms = serializers.BooleanField(default=True)


class PasswordResetDemoSerializer(serializers.Serializer):
    email = serializers.EmailField()
