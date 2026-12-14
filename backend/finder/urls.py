from django.urls import path
from .views import (
    CandidateDetailMarkView,
    JobCandidateListView,
    JobListCreateView,
    JobRetrieveDestroyView,
)

urlpatterns = [
    path("jobs/", JobListCreateView.as_view(), name="job-list-create"),
    path("jobs/<int:pk>/", JobRetrieveDestroyView.as_view(), name="job-detail-destroy"),
    path("jobs/<int:pk>/candidates/", JobCandidateListView.as_view(), name="job-candidates"),
    path("candidates/<int:pk>/", CandidateDetailMarkView.as_view(), name="candidate-detail-mark"),
]
