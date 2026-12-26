from rest_framework import status
from rest_framework.exceptions import (
    APIException,
    AuthenticationFailed,
    NotAuthenticated,
    NotFound,
    PermissionDenied,
    ValidationError,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler


def _extract_message_and_details(data):
    if isinstance(data, dict):
        if "detail" in data and len(data) == 1:
            return str(data["detail"]), {}
        first_key = next(iter(data), None)
        first_val = data[first_key] if first_key else ""
        if isinstance(first_val, list) and first_val:
            message = f"{first_key}: {first_val[0]}" if first_key != "non_field_errors" else str(first_val[0])
        else:
            message = str(first_val)
        return message, data
    if isinstance(data, list) and data:
        return str(data[0]), {"items": data}
    return str(data), {}


def omni_exception_handler(exc, context):
    """
    Formats all DRF exceptions into:
    {"error": {"code": "...", "message": "...", "details": {...}}}
    """
    response = exception_handler(exc, context)
    if response is None:
        return response

    if isinstance(exc, ValidationError):
        code = "VALIDATION_ERROR"
    elif isinstance(exc, NotAuthenticated):
        code = "NOT_AUTHENTICATED"
    elif isinstance(exc, AuthenticationFailed):
        code = "AUTHENTICATION_FAILED"
    elif isinstance(exc, PermissionDenied):
        code = "PERMISSION_DENIED"
    elif isinstance(exc, NotFound):
        code = "NOT_FOUND"
    elif isinstance(exc, APIException):
        code = exc.default_code.upper() if getattr(exc, "default_code", None) else "API_ERROR"
    else:
        code = "ERROR"

    message, details = _extract_message_and_details(response.data)
    response.data = {
        "error": {
            "code": code,
            "message": message,
            "details": details,
        }
    }
    return response


class BusinessRuleError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Business rule violation."
    default_code = "business_rule_violation"
