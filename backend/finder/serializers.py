import os
from django.conf import settings
from django.utils.text import get_valid_filename
from rest_framework import serializers
from .models import Candidate, Job


class JobListSerializer(serializers.ModelSerializer):
    candidate_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "country",
            "status",
            "candidate_count",
            "original_filename",
            "created_at",
        ]


class JobDetailSerializer(serializers.ModelSerializer):
    candidate_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Job
        fields = [
            "id",
            "title",
            "country",
            "status",
            "candidate_count",
            "original_filename",
            "skills",
            "error_message",
            "source_log",
            "search_query",
            "linkedin_search_url",
            "google_search_url",
            "created_at",
        ]
        read_only_fields = fields


class JobCreateSerializer(serializers.ModelSerializer):
    jd_file = serializers.FileField(write_only=True)
    country = serializers.CharField(max_length=100)

    class Meta:
        model = Job
        fields = ["id", "country", "jd_file"]

    def validate_country(self, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Country is required.")
        return cleaned

    def validate_jd_file(self, uploaded_file):
        if not uploaded_file:
            raise serializers.ValidationError("Job description file is required.")

        _, ext = os.path.splitext(uploaded_file.name or "")
        ext = ext.lower()
        allowed = getattr(settings, "ALLOWED_JD_EXTENSIONS", {".pdf", ".docx", ".txt"})
        if ext not in allowed:
            raise serializers.ValidationError(
                f"Unsupported file type '{ext or 'unknown'}'. Allowed types: .pdf, .docx, .txt."
            )

        max_size = getattr(settings, "MAX_JD_UPLOAD_SIZE_BYTES", 5 * 1024 * 1024)
        if uploaded_file.size > max_size:
            raise serializers.ValidationError("File size must not exceed 5 MB.")
        if uploaded_file.size == 0:
            raise serializers.ValidationError("Uploaded file is empty.")

        return uploaded_file

    def create(self, validated_data):
        uploaded_file = validated_data["jd_file"]
        base_name = os.path.basename(uploaded_file.name or "job_description")
        safe_display_name = get_valid_filename(base_name)[:255] or "job_description"
        return Job.objects.create(
            owner=validated_data["owner"],
            country=validated_data["country"],
            jd_file=uploaded_file,
            original_filename=safe_display_name,
        )


class CandidateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Candidate
        fields = [
            "id",
            "name",
            "profile_url",
            "headline",
            "company",
            "location",
            "skills",
            "summary",
            "source",
            "match_percent",
            "marked",
        ]
        read_only_fields = [
            "id",
            "name",
            "profile_url",
            "headline",
            "company",
            "location",
            "skills",
            "summary",
            "source",
            "match_percent",
        ]


class CandidateMarkSerializer(serializers.ModelSerializer):
    class Meta:
        model = Candidate
        fields = ["id", "marked"]


MANUAL_SOURCE_LABEL = "Manual (LinkedIn link)"


class ManualCandidateInputSerializer(serializers.Serializer):
    profile_url = serializers.CharField(max_length=500)
    name = serializers.CharField(max_length=255)
    headline = serializers.CharField(max_length=500, required=False, allow_blank=True, default="")
    company = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    location = serializers.CharField(max_length=255, required=False, allow_blank=True, default="")
    skills = serializers.JSONField(required=False, default=list)
    summary = serializers.CharField(required=False, allow_blank=True, default="")
