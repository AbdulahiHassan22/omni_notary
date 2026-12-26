from rest_framework import serializers
from apps.legal.models import ConflictCheck, Deadline, LegalMatter, MatterParty, MatterTask


class MatterPartySerializer(serializers.ModelSerializer):
    class Meta:
        model = MatterParty
        fields = ["id", "tenant", "matter", "name", "role_in_matter", "contact_info", "created_at"]
        read_only_fields = ["id", "tenant", "created_at"]


class ConflictCheckSerializer(serializers.ModelSerializer):
    resolved_by_name = serializers.CharField(source="resolved_by.full_name", read_only=True, default=None)

    class Meta:
        model = ConflictCheck
        fields = [
            "id",
            "tenant",
            "matter",
            "searched_query",
            "matches_found",
            "resolution",
            "resolved_by",
            "resolved_by_name",
            "resolved_at",
            "notes",
            "created_at",
        ]
        read_only_fields = ["id", "tenant", "matches_found", "resolved_by", "resolved_by_name", "resolved_at", "created_at"]


class MatterTaskSerializer(serializers.ModelSerializer):
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default=None)
    matter_number = serializers.CharField(source="matter.matter_number", read_only=True)
    matter_title = serializers.CharField(source="matter.title", read_only=True)

    class Meta:
        model = MatterTask
        fields = [
            "id",
            "tenant",
            "matter",
            "matter_number",
            "matter_title",
            "title",
            "description",
            "assigned_to",
            "assigned_to_name",
            "priority",
            "status",
            "due_date",
            "requires_review",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "created_at", "updated_at"]


class DeadlineSerializer(serializers.ModelSerializer):
    matter_number = serializers.CharField(source="matter.matter_number", read_only=True)
    matter_title = serializers.CharField(source="matter.title", read_only=True)

    class Meta:
        model = Deadline
        fields = [
            "id",
            "tenant",
            "matter",
            "matter_number",
            "matter_title",
            "title",
            "due_at",
            "reminder_sent",
            "is_completed",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "created_at", "updated_at"]


class LegalMatterSerializer(serializers.ModelSerializer):
    client_name = serializers.CharField(source="client.full_name", read_only=True)
    responsible_lawyer_name = serializers.CharField(
        source="responsible_lawyer.full_name", read_only=True, default=None
    )
    parties = MatterPartySerializer(many=True, read_only=True)
    conflict_checks = ConflictCheckSerializer(many=True, read_only=True)
    tasks = MatterTaskSerializer(many=True, read_only=True)
    deadlines = DeadlineSerializer(many=True, read_only=True)
    open_task_count = serializers.SerializerMethodField()
    pending_approval_count = serializers.SerializerMethodField()

    class Meta:
        model = LegalMatter
        fields = [
            "id",
            "tenant",
            "matter_number",
            "title",
            "category",
            "client",
            "client_name",
            "responsible_lawyer",
            "responsible_lawyer_name",
            "assigned_staff",
            "status",
            "is_confidential",
            "description",
            "opened_at",
            "closed_at",
            "parties",
            "conflict_checks",
            "tasks",
            "deadlines",
            "open_task_count",
            "pending_approval_count",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "tenant", "matter_number", "opened_at", "closed_at", "created_at", "updated_at"]

    def get_open_task_count(self, obj):
        return obj.tasks.exclude(status=MatterTask.Status.DONE).count()

    def get_pending_approval_count(self, obj):
        return obj.approvals.filter(status="PENDING").count()

    def validate(self, attrs):
        user = self.context["request"].user
        if "status" in attrs:
            if self.instance or attrs["status"] != LegalMatter.Status.INTAKE:
                raise serializers.ValidationError({"status": "Use the transition action to change matter status."})
        for field in ("client", "responsible_lawyer"):
            obj = attrs.get(field)
            if obj and obj.tenant_id != user.tenant_id:
                raise serializers.ValidationError({field: "Must belong to your firm."})
        if any(staff.tenant_id != user.tenant_id for staff in attrs.get("assigned_staff", [])):
            raise serializers.ValidationError({"assigned_staff": "Staff must belong to your firm."})
        return attrs
