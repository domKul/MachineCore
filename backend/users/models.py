from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.crypto import salted_hmac

from users.managers import UserManager


class User(AbstractUser):
    username = None
    email = models.EmailField("email address", unique=True)
    email_verified_at = models.DateTimeField(blank=True, null=True)
    must_change_password = models.BooleanField(default=False)
    session_version = models.PositiveIntegerField(default=0)
    is_suspended = models.BooleanField(default=False)

    def _get_session_auth_hash(self, secret=None):
        base_hash = super()._get_session_auth_hash(secret=secret)
        if not self.session_version:
            return base_hash
        return salted_hmac(
            "users.session_version",
            f"{base_hash}:{self.session_version}",
            secret=secret,
            algorithm="sha256",
        ).hexdigest()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    objects = UserManager()

    @property
    def is_platform_admin(self) -> bool:
        return self.is_active and self.is_staff and self.is_superuser

    class Meta:
        verbose_name = "użytkownik"
        verbose_name_plural = "użytkownicy"

    def __str__(self) -> str:
        return self.email


class AccountAdministrationEvent(models.Model):
    actor = models.ForeignKey(
        "users.User", on_delete=models.SET_NULL, null=True, related_name="account_admin_events"
    )
    target_id = models.CharField(max_length=64)
    action = models.CharField(max_length=40)
    changes = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
