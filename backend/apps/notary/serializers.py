from rest_framework import serializers
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry, Service


class ServiceSerializer(serializers.ModelSerializer):
    class Meta:
        model = Service
        fields = [
            "id",
            "tenant",
            "name",
            "category",
            "description",
            "base_fee",
            "duration_minutes",
            "requires_id_verification",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "created_at", "updated_at"]


class AppointmentSerializer(serializers.ModelSerializer):
    office_name = serializers.CharField(source="office.name", read_only=True)
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    client_email = serializers.CharField(source="client.email", read_only=True)
    client_kyc_status = serializers.CharField(source="client.kyc_status", read_only=True)
    service_name = serializers.CharField(source="service.name", read_only=True)
    service_fee = serializers.DecimalField(source="service.base_fee", max_digits=10, decimal_places=2, read_only=True)
    assigned_staff_name = serializers.CharField(source="assigned_staff.full_name", read_only=True, default=None)
    document_count = serializers.IntegerField(source="documents.count", read_only=True)

    class Meta:
        model = Appointment
        fields = [
            "id",
            "tenant",
            "office",
            "office_name",
            "client",
            "client_name",
            "client_email",
            "client_kyc_status",
            "service",
            "service_name",
            "service_fee",
            "assigned_staff",
            "assigned_staff_name",
            "mode",
            "scheduled_start",
            "scheduled_end",
            "status",
            "notes",
            "reference_code",
            "document_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "reference_code", "created_at", "updated_at"]

    def validate(self, attrs):
        user = self.context["request"].user
        for field in ("office", "client", "service", "assigned_staff"):
            obj = attrs.get(field)
            if obj and obj.tenant_id != user.tenant_id:
                raise serializers.ValidationError({field: "Must belong to your firm."})
        start = attrs.get("scheduled_start", getattr(self.instance, "scheduled_start", None))
        end = attrs.get("scheduled_end", getattr(self.instance, "scheduled_end", None))
        if start and end and end <= start:
            raise serializers.ValidationError({"scheduled_end": "End time must be after start time."})
        if attrs.get("status") == Appointment.Status.COMPLETED:
            raise serializers.ValidationError({"status": "Appointments are completed through the notarial act workflow."})
        if not self.instance and attrs.get("status", Appointment.Status.REQUESTED) != Appointment.Status.REQUESTED:
            raise serializers.ValidationError({"status": "New appointments must be requested first."})
        return attrs


class PublicBookingSerializer(serializers.Serializer):
    tenant_slug = serializers.SlugField()
    office = serializers.UUIDField()
    service = serializers.UUIDField()
    mode = serializers.ChoiceField(choices=["IN_PERSON", "REMOTE_DEMO"], default="IN_PERSON")
    scheduled_start = serializers.DateTimeField()
    scheduled_end = serializers.DateTimeField(required=False)
    full_name = serializers.CharField(max_length=200)
    email = serializers.EmailField()
    phone = serializers.CharField(max_length=40, required=False, allow_blank=True)
    client_type = serializers.ChoiceField(choices=["INDIVIDUAL", "BUSINESS"], default="INDIVIDUAL")
    business_name = serializers.CharField(max_length=200, required=False, allow_blank=True)
    address = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)

    def validate(self, attrs):
        if attrs.get("scheduled_end") and attrs["scheduled_end"] <= attrs["scheduled_start"]:
            raise serializers.ValidationError({"scheduled_end": "End time must be after start time."})
        return attrs


class NotarialActSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    notary_name = serializers.CharField(source="notary.full_name", read_only=True, default=None)
    service_name = serializers.CharField(source="service.name", read_only=True)
    appointment_reference = serializers.CharField(source="appointment.reference_code", read_only=True)
    journal_sequence_number = serializers.CharField(
        source="journal_entry.sequence_number", read_only=True, default=None
    )
    has_approved_id = serializers.SerializerMethodField()
    attached_document_count = serializers.SerializerMethodField()

    class Meta:
        model = NotarialAct
        fields = [
            "id",
            "tenant",
            "appointment",
            "appointment_reference",
            "notary",
            "notary_name",
            "client",
            "client_name",
            "service",
            "service_name",
            "act_type",
            "participants",
            "location_text",
            "status",
            "outcome_notes",
            "completed_at",
            "journal_sequence_number",
            "has_approved_id",
            "attached_document_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "tenant",
            "completed_at",
            "journal_sequence_number",
            "has_approved_id",
            "attached_document_count",
            "created_at",
            "updated_at",
        ]

    def validate(self, attrs):
        user = self.context["request"].user
        if self.instance and self.instance.status == NotarialAct.Status.COMPLETED:
            raise serializers.ValidationError("Completed acts cannot be edited.")
        if attrs.get("status") == NotarialAct.Status.COMPLETED:
            raise serializers.ValidationError({"status": "Use the complete action to complete an act."})
        for field in ("appointment", "client", "service", "notary"):
            obj = attrs.get(field)
            if obj and obj.tenant_id != user.tenant_id:
                raise serializers.ValidationError({field: "Must belong to your firm."})
        appointment = attrs.get("appointment", getattr(self.instance, "appointment", None))
        client = attrs.get("client", getattr(self.instance, "client", None))
        service = attrs.get("service", getattr(self.instance, "service", None))
        if appointment and (appointment.client_id != getattr(client, "id", None)
                            or appointment.service_id != getattr(service, "id", None)):
            raise serializers.ValidationError("Client and service must match the appointment.")
        notary = attrs.get("notary")
        if notary and (notary.role != "NOTARY" or notary.pk != user.pk):
            raise serializers.ValidationError({"notary": "The act must be assigned to the current notary."})
        return attrs

    def get_has_approved_id(self, obj):
        from django.utils import timezone
        from apps.clients.models import IdentityCheck

        return IdentityCheck.objects.filter(
            tenant=obj.tenant,
            client=obj.client,
            status=IdentityCheck.Status.APPROVED,
            expires_at__gt=timezone.now(),
        ).exists()

    def get_attached_document_count(self, obj):
        from apps.documents.models import DocumentVersion

        return DocumentVersion.objects.filter(
            tenant=obj.tenant, document__appointment=obj.appointment
        ).values("document_id").distinct().count()


class NotaryJournalEntrySerializer(serializers.ModelSerializer):
    previous_sequence_number = serializers.CharField(
        source="previous_entry.sequence_number", read_only=True, default=None
    )

    class Meta:
        model = NotaryJournalEntry
        fields = [
            "id",
            "tenant",
            "notarial_act",
            "sequence_number",
            "recorded_at",
            "notary_name",
            "client_name",
            "act_type",
            "id_check_reference",
            "evidence_document_ids",
            "fee_charged",
            "previous_entry",
            "previous_sequence_number",
            "correction_note",
            "is_correction",
            "seal_hash",
            "created_at",
        ]
        read_only_fields = fields


class CorrectiveJournalSerializer(serializers.Serializer):
    correction_note = serializers.CharField(min_length=5)
    act_type = serializers.CharField(required=False, allow_blank=True)
    fee_charged = serializers.DecimalField(max_digits=10, decimal_places=2, required=False)
