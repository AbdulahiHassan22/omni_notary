import hashlib
import uuid
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.clients.models import IdentityCheck
from apps.communications.models import Notification
from apps.documents.models import Document, DocumentVersion, SignatureRecord
from apps.notary.models import Appointment, NotarialAct, NotaryJournalEntry
from apps.tenancy.models import Tenant
from apps.tenancy.services import log_audit_event
from config.permissions import RoleCodes


def generate_sequence_number(tenant) -> str:
    year = timezone.now().year
    prefix = f"NJ-{year}-"
    existing = (
        NotaryJournalEntry.objects.select_for_update()
        .filter(tenant=tenant, sequence_number__startswith=prefix)
        .order_by("-sequence_number")
        .values_list("sequence_number", flat=True)
        .first()
    )
    if existing:
        try:
            last_num = int(existing.split("-")[-1])
        except ValueError:
            last_num = NotaryJournalEntry.objects.filter(tenant=tenant).count()
        next_num = last_num + 1
    else:
        next_num = 1
    return f"{prefix}{next_num:04d}"


def validate_no_appointment_overlap(
    *, tenant, office, assigned_staff, scheduled_start, scheduled_end, exclude_id=None
):
    if scheduled_end <= scheduled_start:
        raise ValidationError({"scheduled_end": "End time must be after start time."})

    qs = Appointment.objects.filter(
        tenant=tenant,
        status=Appointment.Status.CONFIRMED,
        scheduled_start__lt=scheduled_end,
        scheduled_end__gt=scheduled_start,
    )
    if exclude_id:
        qs = qs.exclude(id=exclude_id)

    if assigned_staff:
        staff_conflict = qs.filter(assigned_staff=assigned_staff).first()
        if staff_conflict:
            raise ValidationError(
                {
                    "scheduled_start": (
                        f"Double-booking conflict: {assigned_staff.full_name} already has a "
                        f"CONFIRMED appointment ({staff_conflict.reference_code or staff_conflict.id}) "
                        f"overlapping this time slot."
                    )
                }
            )
    else:
        office_conflict = qs.filter(office=office, assigned_staff__isnull=True).first()
        if office_conflict:
            raise ValidationError(
                {
                    "scheduled_start": (
                        f"Office room conflict at {office.name} with confirmed appointment "
                        f"({office_conflict.reference_code or office_conflict.id})."
                    )
                }
            )


@transaction.atomic
def update_appointment_with_rules(*, appointment: Appointment, validated_data: dict, actor, request=None):
    Tenant.objects.select_for_update().get(pk=appointment.tenant_id)
    new_status = validated_data.get("status", appointment.status)
    new_start = validated_data.get("scheduled_start", appointment.scheduled_start)
    new_end = validated_data.get("scheduled_end", appointment.scheduled_end)
    new_staff = validated_data.get("assigned_staff", appointment.assigned_staff)
    new_office = validated_data.get("office", appointment.office)

    if new_status == Appointment.Status.CONFIRMED:
        validate_no_appointment_overlap(
            tenant=appointment.tenant,
            office=new_office,
            assigned_staff=new_staff,
            scheduled_start=new_start,
            scheduled_end=new_end,
            exclude_id=appointment.id,
        )

    old_status = appointment.status
    for attr, val in validated_data.items():
        setattr(appointment, attr, val)
    appointment.save()

    if appointment.client.user and new_status != old_status:
        Notification.objects.create(
            tenant=appointment.tenant,
            recipient=appointment.client.user,
            title=f"Appointment {new_status.replace('_', ' ').title()}",
            body=(
                f"Your appointment for {appointment.service.name} "
                f"({appointment.reference_code}) is now {new_status.replace('_', ' ')}."
            ),
            link="/client",
        )

    log_audit_event(
        action=f"APPOINTMENT_{new_status}",
        target_model="Appointment",
        target_id=appointment.id,
        tenant=appointment.tenant,
        actor=actor,
        changes={
            "old_status": old_status,
            "new_status": new_status,
            "reference_code": appointment.reference_code,
        },
        request=request,
    )
    return appointment


@transaction.atomic
def complete_notarial_act(*, act: NotarialAct, actor, outcome_notes: str = "", request=None):
    Tenant.objects.select_for_update().get(pk=act.tenant_id)
    act = NotarialAct.objects.select_for_update().select_related("appointment", "client", "service", "tenant").get(pk=act.pk)
    # Gate 1: NOTARY role and same tenant
    if actor.role != RoleCodes.NOTARY:
        raise PermissionDenied("Gate 1 failed: Only users with the NOTARY role may complete a notarial act.")
    if actor.tenant_id != act.tenant_id:
        raise PermissionDenied("Gate 1 failed: Cross-tenant notarial execution is forbidden.")
    if act.status == NotarialAct.Status.COMPLETED:
        raise ValidationError({"status": "This notarial act has already been completed."})
    if act.status == NotarialAct.Status.VOIDED:
        raise ValidationError({"status": "A voided notarial act cannot be completed."})
    if act.notary_id != actor.id:
        raise PermissionDenied("Only the notary assigned to this act may complete it.")
    if act.appointment.client_id != act.client_id or act.appointment.service_id != act.service_id:
        raise ValidationError("The act must match its appointment's client and service.")

    now = timezone.now()

    # Gate 2: Approved and non-expired IdentityCheck
    valid_id_check = (
        IdentityCheck.objects.filter(
            tenant=act.tenant,
            client=act.client,
            status=IdentityCheck.Status.APPROVED,
            expires_at__gt=now,
        )
        .order_by("-reviewed_at")
        .first()
    )
    if not valid_id_check:
        raise ValidationError(
            {
                "identity_check": (
                    "Gate 2 failed: Client must have an APPROVED, non-expired IdentityCheck "
                    "before completing this notarial act."
                )
            }
        )

    # Gate 3: At least one Document with a valid DocumentVersion attached to appointment
    docs = list(Document.objects.filter(tenant=act.tenant, appointment=act.appointment))
    doc_versions = list(
        DocumentVersion.objects.filter(tenant=act.tenant, document__in=docs).order_by("-version_number")
    )
    if not doc_versions:
        raise ValidationError(
            {
                "documents": (
                    "Gate 3 failed: At least one Document with a valid DocumentVersion must be "
                    "attached to the appointment before completing this notarial act."
                )
            }
        )

    # Execution
    act.notary = actor
    act.status = NotarialAct.Status.COMPLETED
    act.outcome_notes = outcome_notes or act.outcome_notes
    act.completed_at = now
    act.save()

    seq = generate_sequence_number(act.tenant)
    seal_payload = f"{act.tenant.slug}|{seq}|{act.id}|{actor.email}|{valid_id_check.id}|{now.isoformat()}"
    seal_hash = hashlib.sha256(seal_payload.encode("utf-8")).hexdigest()

    journal_entry = NotaryJournalEntry.objects.create(
        tenant=act.tenant,
        notarial_act=act,
        sequence_number=seq,
        notary_name=actor.full_name,
        client_name=act.client.full_name,
        act_type=act.act_type,
        id_check_reference=f"{valid_id_check.document_type}:{valid_id_check.document_number_masked}",
        evidence_document_ids=[str(d.id) for d in docs],
        fee_charged=act.service.base_fee,
        seal_hash=seal_hash,
    )

    # Attach simulated DEMO_NOTARY_SEAL to the latest version of each attached document
    seen_docs = set()
    for dv in doc_versions:
        if dv.document_id not in seen_docs:
            seen_docs.add(dv.document_id)
            SignatureRecord.objects.create(
                tenant=act.tenant,
                document_version=dv,
                signer_name=actor.full_name,
                signer_role="NOTARY (SIMULATED SEAL)",
                signature_type=SignatureRecord.SignatureType.DEMO_NOTARY_SEAL,
                verification_hash=hashlib.sha256(
                    f"{seal_hash}|{dv.id}|{dv.checksum_sha256}".encode("utf-8")
                ).hexdigest(),
                is_simulated=True,
            )

    # Mark appointment completed
    act.appointment.status = Appointment.Status.COMPLETED
    act.appointment.save(update_fields=["status", "updated_at"])

    if act.client.user:
        Notification.objects.create(
            tenant=act.tenant,
            recipient=act.client.user,
            title="Notarial Act Completed & Sealed (Demo)",
            body=(
                f"Your {act.act_type} has been completed and logged in the immutable journal "
                f"as {seq}. Simulated notary seal applied."
            ),
            link="/client",
        )

    log_audit_event(
        action="NOTARIAL_ACT_COMPLETED",
        target_model="NotarialAct",
        target_id=act.id,
        tenant=act.tenant,
        actor=actor,
        changes={
            "sequence_number": seq,
            "id_check_id": str(valid_id_check.id),
            "document_ids": [str(d.id) for d in docs],
            "seal_hash": seal_hash,
            "is_simulated": True,
        },
        request=request,
    )
    return act, journal_entry


@transaction.atomic
def create_corrective_journal_entry(*, original_entry: NotaryJournalEntry, actor, correction_note: str, act_type=None, fee_charged=None, request=None):
    if actor.role not in (RoleCodes.NOTARY, RoleCodes.FIRM_ADMIN):
        raise PermissionDenied("Only a Notary or Firm Admin may record a corrective journal entry.")
    if actor.tenant_id != original_entry.tenant_id:
        raise PermissionDenied("Cross-tenant journal correction denied.")

    Tenant.objects.select_for_update().get(pk=original_entry.tenant_id)
    seq = generate_sequence_number(original_entry.tenant)
    seal_hash = hashlib.sha256(
        f"CORRECTION|{original_entry.sequence_number}|{seq}|{correction_note}|{uuid.uuid4()}".encode("utf-8")
    ).hexdigest()

    correction = NotaryJournalEntry.objects.create(
        tenant=original_entry.tenant,
        notarial_act=None,
        sequence_number=seq,
        notary_name=actor.full_name,
        client_name=original_entry.client_name,
        act_type=act_type or original_entry.act_type,
        id_check_reference=original_entry.id_check_reference,
        evidence_document_ids=original_entry.evidence_document_ids,
        fee_charged=Decimal(str(fee_charged)) if fee_charged is not None else original_entry.fee_charged,
        previous_entry=original_entry,
        correction_note=correction_note,
        is_correction=True,
        seal_hash=seal_hash,
    )
    log_audit_event(
        action="JOURNAL_CORRECTION_CREATED",
        target_model="NotaryJournalEntry",
        target_id=correction.id,
        tenant=original_entry.tenant,
        actor=actor,
        changes={
            "sequence_number": seq,
            "corrects": original_entry.sequence_number,
            "note": correction_note,
        },
        request=request,
    )
    return correction
