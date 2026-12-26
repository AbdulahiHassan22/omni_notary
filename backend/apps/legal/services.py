from django.db import models, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.clients.models import Client
from apps.legal.models import ConflictCheck, LegalMatter, MatterParty, MatterTask
from apps.tenancy.services import log_audit_event
from config.permissions import RoleCodes


def generate_matter_number(tenant) -> str:
    year = timezone.now().year
    prefix = f"MAT-{year}-"
    existing = (
        LegalMatter.objects.select_for_update()
        .filter(tenant=tenant, matter_number__startswith=prefix)
        .order_by("-matter_number")
        .values_list("matter_number", flat=True)
        .first()
    )
    if existing:
        try:
            last_num = int(existing.split("-")[-1])
        except ValueError:
            last_num = LegalMatter.objects.filter(tenant=tenant).count()
        next_num = last_num + 1
    else:
        next_num = 1
    return f"{prefix}{next_num:04d}"


def run_conflict_search(tenant, query: str, exclude_matter_id=None):
    """Searches existing clients, matter titles, and matter parties inside the tenant."""
    q = query.strip()
    matches = []
    if not q:
        return matches

    clients = Client.objects.filter(tenant=tenant).filter(
        models.Q(full_name__icontains=q) | models.Q(business_name__icontains=q) | models.Q(email__icontains=q)
    )[:10]
    for c in clients:
        matches.append({"type": "CLIENT", "id": str(c.id), "label": c.full_name, "detail": c.email})

    parties = MatterParty.objects.select_related("matter").filter(tenant=tenant, name__icontains=q)
    if exclude_matter_id:
        parties = parties.exclude(matter_id=exclude_matter_id)
    for p in parties[:10]:
        matches.append(
            {
                "type": "MATTER_PARTY",
                "id": str(p.id),
                "label": p.name,
                "detail": f"{p.role_in_matter} in {p.matter.matter_number}",
            }
        )

    matters = LegalMatter.objects.filter(tenant=tenant, title__icontains=q)
    if exclude_matter_id:
        matters = matters.exclude(id=exclude_matter_id)
    for m in matters[:10]:
        matches.append({"type": "MATTER", "id": str(m.id), "label": m.matter_number, "detail": m.title})

    return matches


@transaction.atomic
def transition_matter_status(*, matter: LegalMatter, target_status: str, actor, note: str = "", request=None):
    if actor.role not in (RoleCodes.LAWYER, RoleCodes.FIRM_ADMIN):
        raise PermissionDenied("Only a Lawyer or Firm Admin may transition a legal matter's status.")
    if actor.tenant_id != matter.tenant_id:
        raise PermissionDenied("Cross-tenant access denied.")
    if target_status not in dict(LegalMatter.Status.choices):
        raise ValidationError({"status": f"Invalid target status: {target_status}"})

    old_status = matter.status

    # Gate: CONFLICT_CHECK -> ACTIVE requires CLEAR or WAIVED ConflictCheck
    if target_status == LegalMatter.Status.ACTIVE:
        latest_check = matter.conflict_checks.order_by("-created_at").first()
        has_clear = latest_check and latest_check.resolution in (
            ConflictCheck.Resolution.CLEAR, ConflictCheck.Resolution.WAIVED
        )
        if not has_clear:
            raise ValidationError(
                {
                    "conflict_check": (
                        "Cannot activate a matter unless its latest conflict check is CLEAR or WAIVED."
                    )
                }
            )

    # Gate: -> CLOSED requires all tasks DONE and zero PENDING approvals
    if target_status == LegalMatter.Status.CLOSED:
        incomplete_tasks = matter.tasks.exclude(status=MatterTask.Status.DONE).count()
        if incomplete_tasks > 0:
            raise ValidationError(
                {
                    "tasks": (
                        f"Cannot close matter: {incomplete_tasks} task(s) are not yet DONE."
                    )
                }
            )
        pending_approvals = matter.approvals.filter(status="PENDING").count()
        if pending_approvals > 0:
            raise ValidationError(
                {
                    "approvals": (
                        f"Cannot close matter: {pending_approvals} document approval(s) are still PENDING."
                    )
                }
            )
        matter.closed_at = timezone.now()

    matter.status = target_status
    matter.save()

    log_audit_event(
        action="MATTER_STATUS_TRANSITIONED",
        target_model="LegalMatter",
        target_id=matter.id,
        tenant=matter.tenant,
        actor=actor,
        changes={
            "matter_number": matter.matter_number,
            "old_status": old_status,
            "new_status": target_status,
            "note": note,
        },
        request=request,
    )
    return matter
