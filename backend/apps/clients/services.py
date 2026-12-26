from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from apps.clients.models import Client, IdentityCheck
from apps.communications.models import Notification
from apps.tenancy.services import log_audit_event
from config.permissions import RoleCodes


@transaction.atomic
def review_identity_check(*, identity_check: IdentityCheck, reviewer, decision: str, rejection_reason: str = "", valid_days: int = 365, request=None):
    if reviewer.role not in (RoleCodes.NOTARY, RoleCodes.FIRM_ADMIN, RoleCodes.LAWYER):
        raise PermissionDenied("Only authorized staff (Notary, Lawyer, or Firm Admin) may review identity checks.")
    if identity_check.tenant_id != reviewer.tenant_id:
        raise PermissionDenied("Cross-tenant access denied.")
    if decision == "REJECTED" and not rejection_reason.strip():
        raise ValidationError({"rejection_reason": "A rejection reason is required when rejecting an ID check."})

    now = timezone.now()
    identity_check.status = decision
    identity_check.reviewed_by = reviewer
    identity_check.reviewed_at = now
    if decision == "APPROVED":
        identity_check.expires_at = now + timedelta(days=valid_days)
        identity_check.rejection_reason = ""
        identity_check.client.kyc_status = Client.KYCStatus.VERIFIED
    else:
        identity_check.expires_at = None
        identity_check.rejection_reason = rejection_reason.strip()
        identity_check.client.kyc_status = Client.KYCStatus.REJECTED

    identity_check.save()
    identity_check.client.save(update_fields=["kyc_status", "updated_at"])

    if identity_check.client.user:
        Notification.objects.create(
            tenant=identity_check.tenant,
            recipient=identity_check.client.user,
            title=f"Identity Check {decision.title()}",
            body=(
                f"Your simulated identity check ({identity_check.document_type}) was {decision.lower()}."
                + (f" Reason: {identity_check.rejection_reason}" if identity_check.rejection_reason else "")
            ),
            link="/client",
        )

    log_audit_event(
        action=f"IDENTITY_CHECK_{decision}",
        target_model="IdentityCheck",
        target_id=identity_check.id,
        tenant=identity_check.tenant,
        actor=reviewer,
        changes={
            "client": str(identity_check.client_id),
            "decision": decision,
            "rejection_reason": identity_check.rejection_reason,
            "is_simulated": True,
        },
        request=request,
    )
    return identity_check
