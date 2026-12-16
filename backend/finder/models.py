import os
import uuid
from django.conf import settings
from django.db import models


def jd_upload_path(instance, filename: str) -> str:
    """Generate a safe, non-user-controlled upload path preserving only the validated extension."""
    _, ext = os.path.splitext(filename or "")
    safe_ext = ext.lower() if ext.lower() in {".pdf", ".docx", ".txt"} else ".bin"
    return f"jds/{uuid.uuid4().hex}{safe_ext}"


class Job(models.Model):
    STATUS_PENDING = "pending"
    STATUS_PROCESSING = "processing"
    STATUS_DONE = "done"
    STATUS_FAILED = "failed"

    STATUS_CHOICES = [
        (STATUS_PENDING, "Pending"),
        (STATUS_PROCESSING, "Processing"),
        (STATUS_DONE, "Done"),
        (STATUS_FAILED, "Failed"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        related_name="jobs",
        on_delete=models.CASCADE,
    )
    title = models.CharField(max_length=255, blank=True)
    country = models.CharField(max_length=100)
    jd_file = models.FileField(upload_to=jd_upload_path)
    original_filename = models.CharField(max_length=255, blank=True)
    jd_text = models.TextField(blank=True)
    skills = models.JSONField(default=list)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default=STATUS_PENDING)
    error_message = models.TextField(blank=True)
    source_log = models.JSONField(default=dict, blank=True)
    search_query = models.CharField(max_length=500, blank=True, default="")
    linkedin_search_url = models.URLField(max_length=1000, blank=True, default="")
    google_search_url = models.URLField(max_length=1000, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Job #{self.id} - {self.title or self.original_filename or 'Untitled'} ({self.status})"


class Candidate(models.Model):
    job = models.ForeignKey(Job, related_name="candidates", on_delete=models.CASCADE)
    name = models.CharField(max_length=255)
    profile_url = models.URLField(max_length=500)
    headline = models.CharField(max_length=500, blank=True, default="")
    company = models.CharField(max_length=255, blank=True, default="")
    location = models.CharField(max_length=255, blank=True, default="")
    skills = models.JSONField(default=list)
    summary = models.CharField(max_length=300, blank=True, default="")
    source = models.CharField(max_length=100, blank=True, default="")
    match_percent = models.FloatField()
    marked = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-match_percent", "id"]

    def __str__(self) -> str:
        return f"{self.name} ({self.match_percent}%)"
