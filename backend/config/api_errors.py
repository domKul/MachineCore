import uuid

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        detail = getattr(exc, "message_dict", None) or {"non_field_errors": exc.messages}
        exc = ValidationError(detail)
    elif isinstance(exc, DjangoPermissionDenied):
        exc = PermissionDenied(str(exc))

    response = exception_handler(exc, context)
    if response is None:
        return None

    request = context.get("request")
    request_id = None
    if request is not None:
        supplied = request.headers.get("X-Request-ID", "")
        try:
            request_id = str(uuid.UUID(supplied)) if supplied else None
        except ValueError:
            request_id = None
    request_id = request_id or str(uuid.uuid4())
    status_code = response.status_code
    codes = {
        400: "validation_error",
        401: "authentication_required",
        403: "permission_denied",
        404: "not_found",
        409: "conflict",
        429: "rate_limited",
    }
    messages = {
        400: "Sprawdź wprowadzone dane.",
        401: "Zaloguj się, aby kontynuować.",
        403: "Nie masz uprawnień do tej operacji.",
        404: "Nie znaleziono zasobu.",
        409: "Dane uległy zmianie. Odśwież widok i spróbuj ponownie.",
        429: "Zbyt wiele żądań. Spróbuj ponownie później.",
    }
    data = response.data
    fields = data if isinstance(data, (dict, list)) else {"non_field_errors": [str(data)]}
    if isinstance(fields, dict) and "detail" in fields and len(fields) == 1:
        fields = {}
    response.data = {
        "error": {
            "code": codes.get(status_code, "request_failed"),
            "message": messages.get(status_code, "Nie udało się wykonać żądania."),
            "fields": fields,
            "request_id": request_id,
        }
    }
    return response
