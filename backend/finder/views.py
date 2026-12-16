from django.db.models import Count
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Candidate, Job
from .serializers import (
    MANUAL_SOURCE_LABEL,
    CandidateMarkSerializer,
    CandidateSerializer,
    JobCreateSerializer,
    JobDetailSerializer,
    JobListSerializer,
    ManualCandidateInputSerializer,
)
from .services.link_builder import normalize_profile_url
from .services.profile_sanitizer import ProfileSanitizer
from .services.scoring import compute_match_percent
from .tasks import process_job


def _build_manual_candidate(job: Job, raw_data: dict) -> Candidate:
    """Validate, normalize URL, sanitize, and score a manually added candidate without any network calls."""
    in_ser = ManualCandidateInputSerializer(data=raw_data)
    in_ser.is_valid(raise_exception=True)
    validated = in_ser.validated_data

    try:
        normalized_url = normalize_profile_url(validated["profile_url"])
    except ValueError as exc:
        raise ValueError({"profile_url": [str(exc)]})

    if Candidate.objects.filter(job=job, profile_url__iexact=normalized_url).exists():
        raise ValueError({"profile_url": ["A candidate with this profile URL already exists for this job."]})

    sanitizer = ProfileSanitizer()
    clean = sanitizer.sanitize(
        {
            "name": validated["name"],
            "profile_url": normalized_url,
            "headline": validated.get("headline", ""),
            "company": validated.get("company", ""),
            "location": validated.get("location", ""),
            "skills": validated.get("skills", []),
            "summary": validated.get("summary", ""),
            "source": MANUAL_SOURCE_LABEL,
        },
        default_source=MANUAL_SOURCE_LABEL,
    )
    if not clean["name"]:
        raise ValueError({"name": ["Name is required."]})

    score = compute_match_percent(
        jd_skills=job.skills,
        candidate_skills=clean["skills"],
        jd_title=job.title,
        candidate_headline=clean["headline"],
    )

    return Candidate.objects.create(
        job=job,
        name=clean["name"],
        profile_url=clean["profile_url"],
        headline=clean["headline"],
        company=clean["company"],
        location=clean["location"],
        skills=clean["skills"],
        summary=clean["summary"],
        source=MANUAL_SOURCE_LABEL,
        match_percent=score,
    )


class JobListCreateView(generics.ListCreateAPIView):
    parser_classes = [MultiPartParser, FormParser]

    def get_queryset(self):
        return (
            Job.objects.filter(owner=self.request.user)
            .annotate(candidate_count=Count("candidates"))
            .order_by("-created_at")
        )

    def get_serializer_class(self):
        if self.request.method == "POST":
            return JobCreateSerializer
        return JobListSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        job = serializer.save(owner=request.user)

        process_job.delay(job.id)

        job = self.get_queryset().get(pk=job.pk)
        out_serializer = JobListSerializer(job)
        return Response(out_serializer.data, status=status.HTTP_201_CREATED)


class JobRetrieveDestroyView(generics.RetrieveDestroyAPIView):
    def get_queryset(self):
        return Job.objects.filter(owner=self.request.user).annotate(
            candidate_count=Count("candidates")
        )

    def get_serializer_class(self):
        return JobDetailSerializer

    def perform_destroy(self, instance: Job):
        if instance.jd_file:
            instance.jd_file.delete(save=False)
        instance.delete()


class JobCandidateListCreateView(generics.ListCreateAPIView):
    serializer_class = CandidateSerializer

    ALLOWED_ORDERINGS = {"match_percent", "-match_percent", "name", "-name", "id", "-id"}

    def get_queryset(self):
        job = get_object_or_404(Job, pk=self.kwargs["pk"], owner=self.request.user)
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

    def create(self, request, *args, **kwargs):
        job = get_object_or_404(Job, pk=self.kwargs["pk"], owner=request.user)
        try:
            candidate = _build_manual_candidate(job, request.data)
        except ValueError as exc:
            return Response(exc.args[0], status=status.HTTP_400_BAD_REQUEST)
        return Response(CandidateSerializer(candidate).data, status=status.HTTP_201_CREATED)


class JobCandidateBulkCreateView(APIView):
    """Parse and save multiple lines in format: 'name | profile URL | headline | skills'."""

    def post(self, request, pk: int):
        job = get_object_or_404(Job, pk=pk, owner=request.user)
        raw_text = request.data.get("text")
        lines = request.data.get("lines")

        if raw_text is not None:
            lines = [ln for ln in str(raw_text).splitlines() if ln.strip()]
        if not isinstance(lines, list) or not lines:
            return Response(
                {"detail": "Provide at least one line in format: name | profile URL | headline | skills."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        created_candidates = []
        errors = []
        for idx, line in enumerate(lines, start=1):
            parts = [p.strip() for p in str(line).split("|")]
            if len(parts) < 2 or not parts[0] or not parts[1]:
                errors.append({"line": idx, "raw": line, "error": "Expected at least 'name | profile URL'."})
                continue

            payload = {
                "name": parts[0],
                "profile_url": parts[1],
                "headline": parts[2] if len(parts) > 2 else "",
                "skills": [s.strip() for s in parts[3].split(",") if s.strip()] if len(parts) > 3 else [],
            }
            try:
                cand = _build_manual_candidate(job, payload)
                created_candidates.append(cand)
            except ValueError as exc:
                err_dict = exc.args[0]
                first_msg = next(iter(err_dict.values()))[0] if isinstance(err_dict, dict) else str(err_dict)
                errors.append({"line": idx, "raw": line, "error": first_msg})
            except Exception as exc:
                errors.append({"line": idx, "raw": line, "error": str(exc)})

        status_code = status.HTTP_201_CREATED if created_candidates else status.HTTP_400_BAD_REQUEST
        return Response(
            {
                "created": CandidateSerializer(created_candidates, many=True).data,
                "errors": errors,
            },
            status=status_code,
        )


class CandidateDetailMarkView(generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "options", "head"]

    def get_queryset(self):
        return Candidate.objects.filter(job__owner=self.request.user)

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return CandidateMarkSerializer
        return CandidateSerializer

    def partial_update(self, request, *args, **kwargs):
        instance: Candidate = self.get_object()
        editable_keys = {"name", "profile_url", "headline", "company", "location", "skills", "summary"}
        has_profile_edits = any(k in request.data for k in editable_keys)

        if has_profile_edits and instance.source == MANUAL_SOURCE_LABEL:
            sanitizer = ProfileSanitizer()
            new_url = instance.profile_url
            if "profile_url" in request.data:
                try:
                    new_url = normalize_profile_url(request.data["profile_url"])
                except ValueError as exc:
                    return Response({"profile_url": [str(exc)]}, status=status.HTTP_400_BAD_REQUEST)
                if (
                    Candidate.objects.filter(job=instance.job, profile_url__iexact=new_url)
                    .exclude(pk=instance.pk)
                    .exists()
                ):
                    return Response(
                        {"profile_url": ["A candidate with this profile URL already exists for this job."]},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

            clean = sanitizer.sanitize(
                {
                    "name": request.data.get("name", instance.name),
                    "profile_url": new_url,
                    "headline": request.data.get("headline", instance.headline),
                    "company": request.data.get("company", instance.company),
                    "location": request.data.get("location", instance.location),
                    "skills": request.data.get("skills", instance.skills),
                    "summary": request.data.get("summary", instance.summary),
                    "source": instance.source,
                },
                default_source=instance.source,
            )
            if not clean["name"]:
                return Response({"name": ["Name is required."]}, status=status.HTTP_400_BAD_REQUEST)

            instance.name = clean["name"]
            instance.profile_url = clean["profile_url"]
            instance.headline = clean["headline"]
            instance.company = clean["company"]
            instance.location = clean["location"]
            instance.skills = clean["skills"]
            instance.summary = clean["summary"]
            instance.match_percent = compute_match_percent(
                jd_skills=instance.job.skills,
                candidate_skills=clean["skills"],
                jd_title=instance.job.title,
                candidate_headline=clean["headline"],
            )
            if "marked" in request.data:
                instance.marked = bool(request.data["marked"])
            instance.save()
            return Response(CandidateSerializer(instance).data)

        # Non-manual candidates (or mark-only PATCH): update marked only
        return super().partial_update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance: Candidate = self.get_object()
        if instance.source != MANUAL_SOURCE_LABEL:
            return Response(
                {"detail": "Only manually added candidates can be deleted individually."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return super().destroy(request, *args, **kwargs)
