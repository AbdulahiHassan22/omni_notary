import hashlib
from pathlib import Path
from django.db import models, transaction
from django.http import FileResponse
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.documents.models import Approval, Document, DocumentVersion, SignatureRecord, Template
from apps.documents.serializers import (
    ApprovalSerializer,
    DocumentSerializer,
    DocumentVersionSerializer,
    SignatureRecordSerializer,
    TemplateSerializer,
)
from apps.documents.services import compute_sha256, generate_document_from_template
from apps.tenancy.services import log_audit_event
from config.permissions import IsNotPlatformAdmin, IsTenantMember, RoleCodes
from config.viewsets import TenantScopedViewSet


class TemplateViewSet(TenantScopedViewSet):
    queryset = Template.objects.all()
    serializer_class = TemplateSerializer
    search_fields = ["name", "category"]
    filterset_fields = ["category", "is_active"]

    @action(detail=True, methods=["post"], url_path="generate")
    def generate_pdf(self, request, pk=None):
        if request.user.role not in (RoleCodes.FIRM_ADMIN, RoleCodes.NOTARY, RoleCodes.LAWYER):
            raise PermissionDenied("Only authorized staff may generate documents.")
        template = self.get_object()
        context = request.data.get("context") or {}
        if not isinstance(context, dict):
            raise ValidationError({"context": "Context must be a JSON object of key-value pairs."})
        title = request.data.get("title") or f"{template.name} — Generated"

        document_data = {
            "title": title,
            "client": request.data.get("client") or None,
            "matter": request.data.get("matter") or None,
            "appointment": request.data.get("appointment") or None,
        }
        doc_serializer = DocumentSerializer(data=document_data, context={"request": request})
        doc_serializer.is_valid(raise_exception=True)
        client = doc_serializer.validated_data.get("client")
        matter = doc_serializer.validated_data.get("matter")
        appointment = doc_serializer.validated_data.get("appointment")

        document, version = generate_document_from_template(
            template=template,
            context=context,
            title=title,
            actor=request.user,
            client=client,
            matter=matter,
            appointment=appointment,
        )
        log_audit_event(
            action="TEMPLATE_PDF_GENERATED",
            target_model="Document",
            target_id=document.id,
            tenant=request.user.tenant,
            changes={"template": template.name, "version": version.version_number, "checksum": version.checksum_sha256},
            request=request,
        )
        return Response(
            {
                "document": DocumentSerializer(document).data,
                "version": DocumentVersionSerializer(version).data,
                "disclaimer": "SIMULATED / ASSESSMENT PROTOTYPE — NOT LEGALLY BINDING OR REGULATED",
            },
            status=status.HTTP_201_CREATED,
        )


class DocumentViewSet(TenantScopedViewSet):
    queryset = (
        Document.objects.select_related("client", "matter", "appointment", "uploaded_by")
        .prefetch_related("versions", "versions__signatures", "approvals")
        .all()
    )
    serializer_class = DocumentSerializer
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    search_fields = ["title", "category", "client__full_name", "matter__matter_number"]
    filterset_fields = ["category", "client", "matter", "appointment", "is_restricted"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == RoleCodes.CLIENT:
            return qs.filter(client__user=user, is_restricted=False)
        if user.role == RoleCodes.FIRM_ADMIN:
            return qs
        return qs.filter(
            models.Q(matter__isnull=True)
            | models.Q(matter__is_confidential=False)
            | models.Q(matter__responsible_lawyer=user)
            | models.Q(matter__assigned_staff=user)
        ).distinct()

    def perform_create(self, serializer):
        if self.request.user.role == RoleCodes.CLIENT:
            raise PermissionDenied("Clients must use the document upload endpoint.")
        doc = serializer.save(tenant=self.request.user.tenant, uploaded_by=self.request.user)
        log_audit_event(
            action="DOCUMENT_CREATED",
            target_model="Document",
            target_id=doc.id,
            tenant=self.request.user.tenant,
            changes={"title": doc.title, "category": doc.category},
            request=self.request,
        )

    def perform_update(self, serializer):
        if self.request.user.role == RoleCodes.CLIENT:
            raise PermissionDenied("Clients cannot edit document metadata.")
        serializer.save()

    def perform_destroy(self, instance):
        raise PermissionDenied("Documents cannot be deleted through this endpoint.")

    @action(detail=False, methods=["post"], url_path="upload", parser_classes=[MultiPartParser, FormParser])
    @transaction.atomic
    def upload(self, request):
        file_obj = request.FILES.get("file")
        if not file_obj:
            raise ValidationError({"file": "A file upload is required."})
        if file_obj.size > 15 * 1024 * 1024:
            raise ValidationError({"file": "File must not exceed 15 MB."})
        if Path(file_obj.name).suffix.lower() not in {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx"}:
            raise ValidationError({"file": "Allowed file types: PDF, PNG, JPG, DOC and DOCX."})

        document_id = request.data.get("document_id")
        change_note = request.data.get("change_note", "Uploaded file")
        checksum = compute_sha256(file_obj)

        if document_id:
            document = self.get_queryset().filter(id=document_id).first()
            if not document:
                raise NotFound("Target document not found in your organization.")
            last_ver = document.versions.order_by("-version_number").first()
            next_num = (last_ver.version_number + 1) if last_ver else 1
        else:
            title = request.data.get("title") or file_obj.name
            category = request.data.get("category") or Document.Category.OTHER
            data = {
                "title": title,
                "category": category,
                "client": request.data.get("client") or None,
                "matter": request.data.get("matter") or None,
                "appointment": request.data.get("appointment") or None,
                "is_restricted": request.data.get("is_restricted", False),
            }
            if request.user.role == RoleCodes.CLIENT:
                client = getattr(request.user, "client_profile", None)
                data["client"] = str(client.id) if client else None
                data["is_restricted"] = False
            doc_serializer = self.get_serializer(data=data)
            doc_serializer.is_valid(raise_exception=True)
            document = doc_serializer.save(tenant=request.user.tenant, uploaded_by=request.user)
            next_num = 1

        version = DocumentVersion.objects.create(
            tenant=request.user.tenant,
            document=document,
            version_number=next_num,
            file=file_obj,
            original_filename=file_obj.name,
            content_type=getattr(file_obj, "content_type", "application/octet-stream"),
            file_size=getattr(file_obj, "size", 0),
            checksum_sha256=checksum,
            created_by=request.user,
            change_note=change_note,
        )
        log_audit_event(
            action="DOCUMENT_VERSION_UPLOADED",
            target_model="DocumentVersion",
            target_id=version.id,
            tenant=request.user.tenant,
            changes={
                "document": str(document.id),
                "title": document.title,
                "version_number": next_num,
                "checksum_sha256": checksum,
            },
            request=request,
        )
        return Response(
            {
                "document": DocumentSerializer(document).data,
                "version": DocumentVersionSerializer(version).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["get"], url_path="versions")
    def versions(self, request, pk=None):
        doc = self.get_object()
        return Response(DocumentVersionSerializer(doc.versions.all(), many=True).data)

    @action(detail=True, methods=["post"], url_path="approve")
    @transaction.atomic
    def approve(self, request, pk=None):
        doc = self.get_object()
        decision = request.data.get("status", Approval.Status.APPROVED)
        if decision not in (Approval.Status.APPROVED, Approval.Status.REJECTED, Approval.Status.PENDING):
            raise ValidationError({"status": "Invalid approval status."})
        if request.user.role == RoleCodes.CLIENT and decision != Approval.Status.PENDING:
            raise PermissionDenied("Clients cannot approve documents.")

        comments = request.data.get("comments", "")
        pending = doc.approvals.filter(status=Approval.Status.PENDING).first()
        if pending and decision != Approval.Status.PENDING:
            pending.status = decision
            pending.approver = request.user
            pending.comments = comments
            pending.decided_at = timezone.now()
            pending.save()
            approval = pending
        else:
            approval = Approval.objects.create(
                tenant=doc.tenant,
                document=doc,
                matter=doc.matter,
                requested_by=request.user,
                approver=request.user if decision != Approval.Status.PENDING else None,
                status=decision,
                comments=comments,
                decided_at=timezone.now() if decision != Approval.Status.PENDING else None,
            )

        log_audit_event(
            action=f"DOCUMENT_APPROVAL_{decision}",
            target_model="Approval",
            target_id=approval.id,
            tenant=doc.tenant,
            changes={"document": doc.title, "decision": decision, "comments": comments},
            request=request,
        )
        return Response(ApprovalSerializer(approval).data)

    @action(detail=True, methods=["post"], url_path="sign")
    @transaction.atomic
    def sign(self, request, pk=None):
        doc = self.get_object()
        latest_ver = doc.versions.order_by("-version_number").first()
        if not latest_ver:
            raise ValidationError({"version": "Document has no uploaded version to sign."})

        sig_type = request.data.get("signature_type", SignatureRecord.SignatureType.DEMO_ESIGN)
        if sig_type not in dict(SignatureRecord.SignatureType.choices):
            raise ValidationError({"signature_type": "Invalid signature type."})

        now = timezone.now()
        vhash = hashlib.sha256(
            f"{latest_ver.checksum_sha256}|{request.user.email}|{sig_type}|{now.isoformat()}".encode("utf-8")
        ).hexdigest()
        sig = SignatureRecord.objects.create(
            tenant=doc.tenant,
            document_version=latest_ver,
            signer_name=request.data.get("signer_name") or request.user.full_name,
            signer_role=request.user.role,
            signature_type=sig_type,
            verification_hash=vhash,
            is_simulated=True,
        )
        log_audit_event(
            action="DOCUMENT_SIGNED_DEMO",
            target_model="SignatureRecord",
            target_id=sig.id,
            tenant=doc.tenant,
            changes={"document": doc.title, "version": latest_ver.version_number, "signature_type": sig_type},
            request=request,
        )
        return Response(SignatureRecordSerializer(sig).data, status=status.HTTP_201_CREATED)


class DocumentVersionDownloadView(APIView):
    """Protected streaming download with tenant isolation, confidential check, and audit log."""

    permission_classes = [IsTenantMember, IsNotPlatformAdmin]

    def get(self, request, pk):
        version = (
            DocumentVersion.objects.select_related("document", "document__matter", "document__client")
            .filter(id=pk)
            .first()
        )
        if not version:
            raise NotFound("Document version not found.")
        user = request.user
        if version.tenant_id != user.tenant_id:
            raise PermissionDenied("Cross-tenant download denied.")
        doc = version.document
        if user.role == RoleCodes.CLIENT:
            if doc.is_restricted or not doc.client or doc.client.user_id != user.id:
                raise PermissionDenied("You are not authorized to download this document.")
        elif doc.matter and doc.matter.is_confidential and user.role != RoleCodes.FIRM_ADMIN:
            is_assigned = (
                doc.matter.responsible_lawyer_id == user.id
                or doc.matter.assigned_staff.filter(id=user.id).exists()
            )
            if not is_assigned:
                raise PermissionDenied("Confidential matter file access denied.")

        log_audit_event(
            action="DOCUMENT_DOWNLOADED",
            target_model="DocumentVersion",
            target_id=version.id,
            tenant=version.tenant,
            changes={"document": doc.title, "version_number": version.version_number},
            request=request,
        )
        filename = version.original_filename or f"{doc.title}_v{version.version_number}.pdf"
        return FileResponse(
            version.file.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type=version.content_type or "application/pdf",
        )
