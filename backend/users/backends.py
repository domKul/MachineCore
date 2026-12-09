from django.contrib.auth.backends import ModelBackend


class VerifiedEmailBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if user is not None and user.email_verified_at is not None:
            return user
        return None

    def get_user(self, user_id):
        user = super().get_user(user_id)
        if user is not None and user.email_verified_at is not None:
            return user
        return None
