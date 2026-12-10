from django.contrib import admin
from django.db import connections
from django.http import JsonResponse
from django.urls import include, path
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response


@require_GET
def live_health(_request):
    return JsonResponse({"status": "ok"})


@require_GET
def ready_health(_request):
    try:
        connections["default"].ensure_connection()
    except Exception:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ok"})


@api_view(["GET"])
@permission_classes([AllowAny])
def api_status(_request):
    return Response({"service": "machinecore-api", "status": "ok"})


urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/live", live_health, name="health-live"),
    path("healthz/ready", ready_health, name="health-ready"),
    path("api/v1/status", api_status, name="api-status"),
    path("api/v1/auth/", include("users.urls")),
    path("api/v1/organizations/", include("organizations.urls")),
    path("api/v1/projects/", include("projects.urls")),
    path("api/v1/", include("files_notes.urls")),
    path("api/v1/", include("catalog_costs.urls")),
]
