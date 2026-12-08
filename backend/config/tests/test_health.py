import pytest
from django.test import Client


@pytest.mark.django_db
def test_readiness_endpoint_reports_database_health():
    response = Client().get("/healthz/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_liveness_endpoint_does_not_require_authentication():
    response = Client().get("/healthz/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
