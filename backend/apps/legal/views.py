from django.db import models
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from apps.legal.models import ConflictCheck, Deadline, LegalMatter, MatterParty, MatterTask
from apps.legal.serializers import (
    ConflictCheckSerializer,
    DeadlineSerializer,
    LegalMatterSerializer,
    MatterPartySerializer,
    MatterTaskSerializer,
)
from apps.legal.services import (
    generate_matter_number,
    run_conflict_search,
    transition_matter_status,
)
from apps.tenancy.services import log_audit_event
from config.permissions import RoleCodes
from config.viewsets import TenantScopedViewSet


class LegalMatterViewSet(TenantScopedViewSet):
    queryset = (
        LegalMatter.objects.select_related("client", "responsible_lawyer")
        .prefetch_related("parties", "conflict_checks", "tasks", "deadlines", "assigned_staff")
        .all()
    )
    serializer_class = LegalMatterSerializer
    search_fields = ["matter_number", "title", "category", "client__full_name", "description"]
    filterset_fields = ["status", "is_confidential", "category", "responsible_lawyer", "client"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user, is_confidential=False)
        if user.role == RoleCodes.FIRM_ADMIN:
            return qs
        # Confidential matters accessible ONLY to responsible_lawyer, assigned_staff, and FIRM_ADMIN
        return qs.filter(
            models.Q(is_confidential=False)
            | models.Q(responsible_lawyer=user)
            | models.Q(assigned_staff=user)
        ).distinct()

    def perform_create(self, serializer):
        user = self.request.user
        if user.role not in (RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN, RoleCodes.RECEPTIONIST):
            raise PermissionDenied("Not authorized to create legal matters.")
        matter_number = generate_matter_number(user.tenant)
        lawyer = serializer.validated_data.get("responsible_lawyer") or (
            user if user.role == RoleCodes.LAWYER else None
        )
        matter = serializer.save(
            tenant=user.tenant, matter_number=matter_number, responsible_lawyer=lawyer
        )
        log_audit_event(
            action="MATTER_CREATED",
            target_model="LegalMatter",
            target_id=matter.id,
            tenant=user.tenant,
            changes={"matter_number": matter_number, "title": matter.title, "is_confidential": matter.is_confidential},
            request=self.request,
        )

    def perform_update(self, serializer):
        if self.request.user.role not in (RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN):
            raise PermissionDenied("Only lawyers or firm admins may edit matters.")
        serializer.save()

    def perform_destroy(self, instance):
        raise PermissionDenied("Matters must be archived rather than deleted.")

    @action(detail=True, methods=["post"], url_path="transition")
    def transition(self, request, pk=None):
        matter = self.get_object()
        target_status = request.data.get("status", "")
        note = request.data.get("note", "")
        updated = transition_matter_status(
            matter=matter, target_status=target_status, actor=request.user, note=note, request=request
        )
        return Response(LegalMatterSerializer(updated).data)

    @action(detail=True, methods=["get", "post"], url_path="conflict-checks")
    def conflict_checks(self, request, pk=None):
        matter = self.get_object()
        if request.method == "GET":
            return Response(ConflictCheckSerializer(matter.conflict_checks.all(), many=True).data)
        if request.user.role not in (RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN):
            raise PermissionDenied("Only lawyers or firm admins may run conflict checks.")
        query = request.data.get("searched_query", matter.client.full_name)
        resolution = request.data.get("resolution", ConflictCheck.Resolution.CLEAR)
        notes = request.data.get("notes", "")
        matches = run_conflict_search(matter.tenant, query, exclude_matter_id=matter.id)
        cc = ConflictCheck.objects.create(
            tenant=matter.tenant,
            matter=matter,
            searched_query=query,
            matches_found=matches,
            resolution=resolution,
            resolved_by=request.user,
            resolved_at=timezone.now(),
            notes=notes,
        )
        log_audit_event(
            action="CONFLICT_CHECK_RECORDED",
            target_model="ConflictCheck",
            target_id=cc.id,
            tenant=matter.tenant,
            changes={"matter": matter.matter_number, "query": query, "resolution": resolution, "match_count": len(matches)},
            request=request,
        )
        return Response(ConflictCheckSerializer(cc).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="tasks")
    def matter_tasks(self, request, pk=None):
        matter = self.get_object()
        if request.method == "GET":
            return Response(MatterTaskSerializer(matter.tasks.all(), many=True).data)
        if request.user.role not in (RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN, RoleCodes.RECEPTIONIST):
            raise PermissionDenied("Not authorized to create tasks.")
        data = request.data.copy()
        data["matter"] = str(matter.id)
        serializer = MatterTaskSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        task = serializer.save(tenant=matter.tenant, matter=matter)
        log_audit_event(
            action="MATTER_TASK_CREATED",
            target_model="MatterTask",
            target_id=task.id,
            tenant=matter.tenant,
            changes={"matter": matter.matter_number, "title": task.title},
            request=request,
        )
        return Response(MatterTaskSerializer(task).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="deadlines")
    def matter_deadlines(self, request, pk=None):
        matter = self.get_object()
        if request.method == "GET":
            return Response(DeadlineSerializer(matter.deadlines.all(), many=True).data)
        data = request.data.copy()
        data["matter"] = str(matter.id)
        serializer = DeadlineSerializer(data=data)
        serializer.is_valid(raise_exception=True)
        deadline = serializer.save(tenant=matter.tenant, matter=matter)
        return Response(DeadlineSerializer(deadline).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="parties")
    def matter_parties(self, request, pk=None):
        matter = self.get_object()
        if request.method == "GET":
            return Response(MatterPartySerializer(matter.parties.all(), many=True).data)
        data = request.data.copy()
        data["matter"] = str(matter.id)
        serializer = MatterPartySerializer(data=data)
        serializer.is_valid(raise_exception=True)
        party = serializer.save(tenant=matter.tenant, matter=matter)
        return Response(MatterPartySerializer(party).data, status=status.HTTP_201_CREATED)


class MatterTaskViewSet(TenantScopedViewSet):
    queryset = MatterTask.objects.select_related("matter", "assigned_to").all()
    serializer_class = MatterTaskSerializer
    search_fields = ["title", "description", "matter__matter_number"]
    filterset_fields = ["status", "priority", "matter", "assigned_to", "requires_review"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.none()
        if user.role == RoleCodes.FIRM_ADMIN:
            return qs
        return qs.filter(
            models.Q(matter__is_confidential=False)
            | models.Q(matter__responsible_lawyer=user)
            | models.Q(matter__assigned_staff=user)
            | models.Q(assigned_to=user)
        ).distinct()


class DeadlineViewSet(TenantScopedViewSet):
    queryset = Deadline.objects.select_related("matter").all()
    serializer_class = DeadlineSerializer
    filterset_fields = ["is_completed", "matter"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(matter__client__user=user, matter__is_confidential=False)
        if user.role == RoleCodes.FIRM_ADMIN:
            return qs
        return qs.filter(
            models.Q(matter__is_confidential=False)
            | models.Q(matter__responsible_lawyer=user)
            | models.Q(matter__assigned_staff=user)
        ).distinct()
