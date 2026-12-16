import os
import tempfile
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from finder.models import Candidate, Job
from finder.tasks import process_job

User = get_user_model()


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    CELERY_TASK_ALWAYS_EAGER=True,
    CANDIDATE_SOURCE="mock",
    ANTHROPIC_API_KEY="",
)
class ProcessJobTaskTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="task_u", email="t@example.com", password="StrongPass123!")

    def test_process_job_with_mock_source(self):
        jd_bytes = (
            b"Job Title: Full Stack Engineer\n"
            b"We are looking for a Full Stack Engineer skilled in Python, Django, React, "
            b"TypeScript, PostgreSQL, and Docker.\n"
        )
        uploaded = SimpleUploadedFile("fullstack.txt", jd_bytes, content_type="text/plain")
        job = Job.objects.create(
            owner=self.user,
            country="India",
            jd_file=uploaded,
            original_filename="fullstack.txt",
        )

        process_job(job.id)
        job.refresh_from_db()

        self.assertEqual(job.status, Job.STATUS_DONE)
        self.assertEqual(job.title, "Full Stack Engineer")
        self.assertIn("Python", job.skills)
        self.assertIn("React", job.skills)

        count = Candidate.objects.filter(job=job).count()
        self.assertGreaterEqual(count, 15)
        self.assertLessEqual(count, 30)

        for c in Candidate.objects.filter(job=job):
            self.assertGreaterEqual(c.match_percent, 0.0)
            self.assertLessEqual(c.match_percent, 100.0)

    def test_process_job_failure_sets_failed_status(self):
        uploaded = SimpleUploadedFile("whitespace.txt", b"   \n  ", content_type="text/plain")
        job = Job.objects.create(
            owner=self.user,
            country="India",
            jd_file=uploaded,
            original_filename="whitespace.txt",
        )

        process_job(job.id)
        job.refresh_from_db()

        self.assertEqual(job.status, Job.STATUS_FAILED)
        self.assertTrue(len(job.error_message) > 0)

    def test_process_job_with_csv_source_sanitizes_fields(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as f:
            f.write(
                "name,profile_url,headline,company,location,skills,summary,email,phone\n"
                "Vikram Rao,https://example.com/vikram,<b>Python Dev</b>,DataPulse,Hyderabad,Python;Docker,"
                "Bio vikram@x.com +91 98765 43210,vikram@x.com,9876543210\n"
            )
            csv_path = f.name

        try:
            uploaded = SimpleUploadedFile("jd.txt", b"Title: Python Dev\nPython, Docker", content_type="text/plain")
            job = Job.objects.create(owner=self.user, country="India", jd_file=uploaded, original_filename="jd.txt")
            with override_settings(CANDIDATE_SOURCE="csv", CANDIDATE_CSV_PATH=csv_path):
                process_job(job.id)
            job.refresh_from_db()
            self.assertEqual(job.status, Job.STATUS_DONE)
            c = Candidate.objects.get(job=job)
            self.assertEqual(c.headline, "Python Dev")
            self.assertEqual(c.company, "DataPulse")
            self.assertEqual(c.location, "Hyderabad")
            self.assertEqual(c.source, "CSV")
            self.assertNotIn("vikram@x.com", c.summary)
            self.assertNotIn("98765", c.summary)
        finally:
            if os.path.exists(csv_path):
                os.remove(csv_path)

    def test_process_job_with_api_source_sanitizes_extra_fields(self):
        uploaded = SimpleUploadedFile("jd.txt", b"Title: Backend Engineer\nPython", content_type="text/plain")
        job = Job.objects.create(owner=self.user, country="India", jd_file=uploaded, original_filename="jd.txt")

        mock_api_results = [
            {
                "name": "Meera Iyer",
                "profile_url": "https://example.com/meera",
                "headline": "Backend Engineer",
                "company": "CloudScale",
                "location": "Bengaluru",
                "skills": ["Python", "AWS"],
                "summary": "A" * 350,
                "source": "PartnerAPI",
                "email": "meera@secret.com",
                "salary": "50LPA",
            }
        ]
        with override_settings(CANDIDATE_SOURCE="api"):
            with patch("finder.services.sources.api_source.ApiSource.search", return_value=mock_api_results):
                process_job(job.id)

        job.refresh_from_db()
        self.assertEqual(job.status, Job.STATUS_DONE)
        c = Candidate.objects.get(job=job)
        self.assertEqual(len(c.summary), 300)
        self.assertEqual(c.source, "PartnerAPI")
