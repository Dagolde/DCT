from django.urls import path
from .views import (
    RegisterOrganizationView, LoginView, AgentLoginView,
    LogoutView, VerifyEmailView, ChangePasswordView, ProfileView,
)

urlpatterns = [
    path("register/", RegisterOrganizationView.as_view(), name="register"),
    path("login/", LoginView.as_view(), name="login"),
    path("agent/login/", AgentLoginView.as_view(), name="agent-login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("profile/", ProfileView.as_view(), name="profile"),
]
