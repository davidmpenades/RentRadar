from django.urls import path

from apps.users.views import (
    CurrentSessionView,
    DisplayNameSkipView,
    LoginView,
    LogoutView,
    ProfileView,
    RegisterView,
)

urlpatterns = [
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/session/", CurrentSessionView.as_view(), name="auth-session"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("me/profile/", ProfileView.as_view(), name="me-profile"),
    path("me/profile/skip/", DisplayNameSkipView.as_view(), name="me-profile-skip"),
]
