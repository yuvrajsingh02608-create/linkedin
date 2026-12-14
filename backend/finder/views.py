from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from .models import Candidate, Job
from .serializers import (
    CandidateMarkSerializer,
    CandidateSerializer,
    JobCreateSerializer,
    JobDetailSerializer,
    JobListSerializer,
)
from .tasks import process_job


class JobListCreateView(generics.ListCreateAPIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return Job.objects.annotate(candidate_count=Count("candidates")).order_by("-created_at")

    def get_serializer_class(self):
        if self.request.method == "POST":
            return JobCreateSerializer
        return JobListSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.save()

        process_job.delay(job.id)

        # Refresh so eager execution updates are reflected in the response
        job = self.get_queryset().get(pk=job.pk)
        out_serializer = JobListSerializer(job)
        return Response(out_serializer.data, status=status.HTTP_201_CREATED)


class JobRetrieveDestroyView(generics.RetrieveDestroyAPIView):
    def get_queryset(self):
        return Job.objects.annotate(candidate_count=Count("candidates"))

    def get_serializer_class(self):
        return JobDetailSerializer

    def perform_destroy(self, instance: Job):
        # Remove uploaded file from storage before deleting DB record
        if instance.jd_file:
            instance.jd_file.delete(save=False)
        instance.delete()


class JobCandidateListView(generics.ListAPIView):
    serializer_class = CandidateSerializer

    ALLOWED_ORDERINGS = {"match_percent", "-match_percent", "name", "-name", "id", "-id"}

    def get_queryset(self):
        job = get_object_or_404(Job, pk=self.kwargs["pk"])
        qs = Candidate.objects.filter(job=job)

        marked_param = self.request.query_params.get("marked")
        if marked_param is not None:
            if marked_param.lower() == "true":
                qs = qs.filter(marked=True)
            elif marked_param.lower() == "false":
                qs = qs.filter(marked=False)

        ordering = self.request.query_params.get("ordering", "-match_percent")
        if ordering in self.ALLOWED_ORDERINGS:
            qs = qs.order_by(ordering, "id")
        else:
            qs = qs.order_by("-match_percent", "id")

        return qs


class CandidateDetailMarkView(generics.RetrieveUpdateAPIView):
    queryset = Candidate.objects.all()
    http_method_names = ["get", "patch", "options", "head"]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return CandidateMarkSerializer
        return CandidateSerializer
