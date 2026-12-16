from django.urls import path
from .auth_views import (
    AuthConfigView,
    ChangePasswordView,
    CsrfCookieView,
    LoginView,
    LogoutView,
    MeView,
    RegisterView,
)
from .views import (
    CandidateDetailMarkView,
    JobCandidateBulkCreateView,
    JobCandidateListCreateView,
    JobListCreateView,
    JobRetrieveDestroyView,
)

urlpatterns = [
    path("auth/csrf/", CsrfCookieView.as_view(), name="auth-csrf"),
    path("auth/config/", AuthConfigView.as_view(), name="auth-config"),
    path("auth/register/", RegisterView.as_view(), name="auth-register"),
    path("auth/login/", LoginView.as_view(), name="auth-login"),
    path("auth/logout/", LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", MeView.as_view(), name="auth-me"),
    path("auth/change-password/", ChangePasswordView.as_view(), name="auth-change-password"),
    path("jobs/", JobListCreateView.as_view(), name="job-list-create"),
    path("jobs/<int:pk>/", JobRetrieveDestroyView.as_view(), name="job-detail-destroy"),
    path("jobs/<int:pk>/candidates/", JobCandidateListCreateView.as_view(), name="job-candidates"),
    path("jobs/<int:pk>/candidates/bulk/", JobCandidateBulkCreateView.as_view(), name="job-candidates-bulk"),
    path("candidates/<int:pk>/", CandidateDetailMarkView.as_view(), name="candidate-detail-mark"),
]
