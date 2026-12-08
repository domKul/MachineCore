import pytest
from django.contrib.auth import get_user_model

User = get_user_model()


@pytest.mark.django_db
def test_email_is_the_login_identifier_and_is_normalized():
    user = User.objects.create_user(email="Engineer@Example.com", password="safe-test-password")

    assert user.email == "engineer@example.com"
    assert User.USERNAME_FIELD == "email"
    assert user.check_password("safe-test-password")
    assert User.objects.get_by_natural_key("Engineer@EXAMPLE.com") == user


@pytest.mark.django_db
def test_user_manager_requires_email():
    with pytest.raises(ValueError, match="email address is required"):
        User.objects.create_user(email="", password="safe-test-password")
