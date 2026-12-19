from django.http import JsonResponse


class ForcedPasswordChangeMiddleware:
    allowed_paths = {
        "/api/v1/auth/csrf/",
        "/api/v1/auth/me/",
        "/api/v1/auth/logout/",
        "/api/v1/auth/password/change/",
        "/api/v1/auth/password-reset/",
        "/api/v1/auth/password-reset/confirm/",
    }

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if (
            request.path.startswith("/api/")
            and request.path not in self.allowed_paths
            and user is not None
            and user.is_authenticated
            and user.must_change_password
        ):
            return JsonResponse(
                {
                    "error": {
                        "code": "password_change_required",
                        "message": "Zmień hasło przed rozpoczęciem pracy.",
                        "fields": {},
                    }
                },
                status=403,
            )
        if (
            request.path.startswith("/admin/")
            and user is not None
            and user.is_authenticated
            and user.must_change_password
        ):
            return JsonResponse({"detail": "Zmień hasło przed wejściem do panelu."}, status=403)
        return self.get_response(request)
