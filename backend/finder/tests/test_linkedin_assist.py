import os
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from finder.models import Candidate, Job

User = get_user_model()
from finder.services.link_builder import (
    build_google_search_url,
    build_linkedin_search_url,
    build_search_query,
    normalize_profile_url,
)


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    CELERY_TASK_ALWAYS_EAGER=True,
    CANDIDATE_SOURCE="mock",
)
class LinkedInAssistTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="assist_u", email="a@example.com", password="StrongPass123!")
        self.client.force_authenticate(user=self.user)
    def test_url_encoding_with_quotes_ampersands_and_non_ascii(self):
        q = build_search_query('Lead "R&D" & Café Engineer', ["Python", "REST API", "Docker"], "São Paulo")
        li_url = build_linkedin_search_url(q)
        g_url = build_google_search_url(q)

        self.assertTrue(li_url.startswith("https://www.linkedin.com/search/results/people/?keywords="))
        self.assertTrue(g_url.startswith("https://www.google.com/search?q="))
        self.assertNotIn(" ", li_url)
        self.assertNotIn(" ", g_url)
        self.assertIn("%26", li_url)
        self.assertIn("Caf%C3%A9", li_url)
        self.assertIn("site%3Alinkedin.com%2Fin", g_url)

    def test_only_link_builder_contains_linkedin_search_in_backend(self):
        backend_finder = Path(__file__).resolve().parent.parent
        hits = []
        for py_file in backend_finder.rglob("*.py"):
            if "tests" in py_file.parts:
                continue
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            if "linkedin.com/search" in text:
                hits.append(py_file.name)
        self.assertEqual(hits, ["link_builder.py"])

    def test_normalize_profile_url_strips_tracking_params(self):
        norm = normalize_profile_url("https://www.linkedin.com/in/ananya-verma/?trk=public_profile&utm_source=x#top")
        self.assertEqual(norm, "https://www.linkedin.com/in/ananya-verma")

    def test_manual_add_makes_zero_network_calls_sanitizes_and_rejects_duplicates(self):
        uploaded = SimpleUploadedFile("jd.txt", b"Job Title: Python Dev\nPython, Django", content_type="text/plain")
        job = Job.objects.create(
            owner=self.user,
            country="India",
            jd_file=uploaded,
            title="Python Dev",
            skills=["Python", "Django"],
            status=Job.STATUS_DONE,
        )

        def _fail_net(*args, **kwargs):
            raise AssertionError("Network call must never be made!")

        payload = {
            "profile_url": "https://www.linkedin.com/in/rohan-dev/?trk=123",
            "name": "<b>Rohan</b> Dev",
            "headline": "Senior Python Dev rohan@private.com",
            "company": "CloudScale",
            "location": "Bengaluru, India",
            "skills": ["Python", "Django"],
            "summary": "Public notes +91 98765 43210 " + ("X" * 350),
            "email": "rohan@private.com",
            "phone": "9876543210",
        }

        with patch("urllib.request.urlopen", side_effect=_fail_net), \
             patch("requests.Session.request", side_effect=_fail_net), \
             patch("httpx.Client.request", side_effect=_fail_net):
            res = self.client.post(
                reverse("job-candidates", kwargs={"pk": job.id}),
                payload,
                format="json",
            )
            self.assertEqual(res.status_code, status.HTTP_201_CREATED)
            data = res.data
            self.assertEqual(data["profile_url"], "https://www.linkedin.com/in/rohan-dev")
            self.assertEqual(data["name"], "Rohan Dev")
            self.assertEqual(data["source"], "Manual (LinkedIn link)")
            self.assertNotIn("email", data)
            self.assertNotIn("phone", data)
            self.assertNotIn("rohan@private.com", data["headline"])
            self.assertNotIn("98765", data["summary"])
            self.assertEqual(len(data["summary"]), 300)
            self.assertGreater(data["match_percent"], 80.0)

            # Duplicate normalized URL rejected
            dup_res = self.client.post(
                reverse("job-candidates", kwargs={"pk": job.id}),
                {"profile_url": "https://www.linkedin.com/in/rohan-dev", "name": "Rohan Dup"},
                format="json",
            )
            self.assertEqual(dup_res.status_code, status.HTTP_400_BAD_REQUEST)

            # Edit manual candidate
            edit_res = self.client.patch(
                reverse("candidate-detail-mark", kwargs={"pk": data["id"]}),
                {"company": "NewCorp", "marked": True},
                format="json",
            )
            self.assertEqual(edit_res.status_code, status.HTTP_200_OK)
            self.assertEqual(edit_res.data["company"], "NewCorp")
            self.assertTrue(edit_res.data["marked"])

            # Delete manual candidate
            del_res = self.client.delete(reverse("candidate-detail-mark", kwargs={"pk": data["id"]}))
            self.assertEqual(del_res.status_code, status.HTTP_204_NO_CONTENT)

    def test_bulk_paste_creates_valid_and_reports_per_line_errors(self):
        uploaded = SimpleUploadedFile("jd.txt", b"Python", content_type="text/plain")
        job = Job.objects.create(owner=self.user, country="India", jd_file=uploaded, title="Python Dev", skills=["Python"], status=Job.STATUS_DONE)

        bulk_text = (
            "Ananya | https://www.linkedin.com/in/ananya | Python Dev | Python, Django\n"
            "BadLineWithoutPipe\n"
            "Ananya Dup | https://www.linkedin.com/in/ananya/?trk=x | Python Dev | Python\n"
        )
        res = self.client.post(
            reverse("job-candidates-bulk", kwargs={"pk": job.id}),
            {"text": bulk_text},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(len(res.data["created"]), 1)
        self.assertEqual(len(res.data["errors"]), 2)

        # Non-manual candidate cannot be deleted individually
        auto = Candidate.objects.create(
            job=job,
            name="Auto",
            profile_url="https://example.com/auto",
            source="MockDirectory",
            match_percent=50.0,
        )
        del_auto = self.client.delete(reverse("candidate-detail-mark", kwargs={"pk": auto.id}))
        self.assertEqual(del_auto.status_code, status.HTTP_403_FORBIDDEN)
