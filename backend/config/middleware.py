from threading import local
from django.conf import settings

_thread_locals = local()


def get_current_request():
    return getattr(_thread_locals, "request", None)


def get_client_ip(request):
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


class TenantAndAuditContextMiddleware:
    """
    Attaches request context (IP address, tenant reference) and adds the mandatory
    assessment prototype disclaimer header to every API response.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _thread_locals.request = request
        request.client_ip = get_client_ip(request)
        request.active_tenant = None
        if getattr(request, "user", None) and request.user.is_authenticated:
            request.active_tenant = getattr(request.user, "tenant", None)

        try:
            response = self.get_response(request)
        finally:
            _thread_locals.request = None

        response["X-Prototype-Notice"] = settings.PROTOTYPE_NOTICE
        return response
