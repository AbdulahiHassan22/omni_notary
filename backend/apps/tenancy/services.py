from config.middleware import get_client_ip, get_current_request
from apps.tenancy.models import AuditEvent


def log_audit_event(
    *,
    action: str,
    target_model: str,
    target_id="",
    tenant=None,
    actor=None,
    changes=None,
    request=None,
    ip_address=None,
):
    req = request or get_current_request()
    if actor is None and req is not None and getattr(req, "user", None) and req.user.is_authenticated:
        actor = req.user
    if tenant is None and actor is not None:
        tenant = getattr(actor, "tenant", None)
    if ip_address is None and req is not None:
        ip_address = getattr(req, "client_ip", None) or get_client_ip(req)

    return AuditEvent.objects.create(
        tenant=tenant,
        actor=actor,
        actor_email=getattr(actor, "email", "") or "system",
        action=action,
        target_model=target_model,
        target_id=str(target_id) if target_id else "",
        changes=changes or {},
        ip_address=ip_address,
    )
