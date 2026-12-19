from django.urls import path

from users import account_api, api

urlpatterns = [
    path("platform/test-email/", account_api.send_test_email_view, name="platform-test-email"),
    path("platform/accounts/", account_api.account_list, name="platform-accounts"),
    path("platform/accounts/<int:user_id>/", account_api.account_detail, name="platform-account"),
    path(
        "platform/accounts/<int:user_id>/memberships/<uuid:membership_id>/",
        account_api.account_membership,
        name="platform-account-membership",
    ),
    path("csrf/", api.csrf_cookie, name="csrf-cookie"),
    path("login/", api.login_view, name="login"),
    path("logout/", api.logout_view, name="logout"),
    path("me/", api.me_view, name="me"),
    path("invitations/accept/", api.invitation_accept_view, name="invitation-accept"),
    path("email/verify/", api.email_verification_view, name="email-verify"),
    path(
        "email/resend-verification/", api.resend_verification_view, name="email-resend-verification"
    ),
    path("password-reset/", api.password_reset_request_view, name="password-reset"),
    path("password-reset/confirm/", api.password_reset_confirm_view, name="password-reset-confirm"),
    path("password/change/", api.password_change_view, name="password-change"),
]
