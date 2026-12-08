from django.urls import path

from identity.api_views import (
    CsrfCookieView,
    EmailVerificationConfirmView,
    EmailVerificationRequestView,
    InvitationAcceptView,
    LoginView,
    LogoutView,
    OrganizationDetailView,
    OrganizationInvitationRevokeView,
    OrganizationInvitationsView,
    OrganizationListCreateView,
    OrganizationMemberDetailView,
    OrganizationMembersView,
    OrganizationSwitchView,
    PasswordChangeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    SessionView,
)

urlpatterns = [
    path("auth/csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/session/", SessionView.as_view(), name="auth-session"),
    path("auth/password/change/", PasswordChangeView.as_view(), name="auth-password-change"),
    path("auth/password/reset/", PasswordResetRequestView.as_view(), name="auth-password-reset"),
    path(
        "auth/password/reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="auth-password-reset-confirm",
    ),
    path(
        "auth/email-verification/request/",
        EmailVerificationRequestView.as_view(),
        name="auth-email-verification-request",
    ),
    path(
        "auth/email-verification/confirm/",
        EmailVerificationConfirmView.as_view(),
        name="auth-email-verification-confirm",
    ),
    path("invitations/accept/", InvitationAcceptView.as_view(), name="invitation-accept"),
    path("organizations/", OrganizationListCreateView.as_view(), name="organization-list-create"),
    path(
        "organizations/<uuid:organization_id>/",
        OrganizationDetailView.as_view(),
        name="organization-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/switch/",
        OrganizationSwitchView.as_view(),
        name="organization-switch",
    ),
    path(
        "organizations/<uuid:organization_id>/members/",
        OrganizationMembersView.as_view(),
        name="organization-members",
    ),
    path(
        "organizations/<uuid:organization_id>/members/<uuid:membership_id>/",
        OrganizationMemberDetailView.as_view(),
        name="organization-member-detail",
    ),
    path(
        "organizations/<uuid:organization_id>/invitations/",
        OrganizationInvitationsView.as_view(),
        name="organization-invitations",
    ),
    path(
        "organizations/<uuid:organization_id>/invitations/<uuid:invitation_id>/revoke/",
        OrganizationInvitationRevokeView.as_view(),
        name="organization-invitation-revoke",
    ),
]
