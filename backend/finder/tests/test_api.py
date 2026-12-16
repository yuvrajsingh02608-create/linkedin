import os
import tempfile
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase
from finder.models import Candidate, Job

User = get_user_model()


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    CELERY_TASK_ALWAYS_EAGER=True,
    CANDIDATE_SOURCE="mock",
)
class JobApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="recruiter", email="r@example.com", password="StrongPass123!")
        self.client.force_authenticate(user=self.user)
    def test_create_job_valid_txt_and_list(self):
        jd_content = (
            b"Job Title: Senior Python Developer\n"
            b"Skills: Python, Django, PostgreSQL, Docker, React\n"
        )
        uploaded = SimpleUploadedFile("backend_jd.txt", jd_content, content_type="text/plain")

        with patch("finder.views.process_job.delay") as mock_delay:
            res = self.client.post(
                reverse("job-list-create"),
                {"country": "India", "jd_file": uploaded},
                format="multipart",
            )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        mock_delay.assert_called_once()
        self.assertEqual(res.data["country"], "India")
        self.assertEqual(res.data["original_filename"], "backend_jd.txt")

        list_res = self.client.get(reverse("job-list-create"))
        self.assertEqual(list_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(list_res.data), 1)

    def test_file_validation_rejects_bad_extension(self):
        bad_file = SimpleUploadedFile("malware.exe", b"MZ...", content_type="application/octet-stream")
        res = self.client.post(
            reverse("job-list-create"),
            {"country": "India", "jd_file": bad_file},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("jd_file", res.data)

    def test_file_validation_rejects_oversized_file(self):
        oversized = SimpleUploadedFile(
            "huge.txt",
            b"a" * (5 * 1024 * 1024 + 10),
            content_type="text/plain",
        )
        res = self.client.post(
            reverse("job-list-create"),
            {"country": "India", "jd_file": oversized},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("jd_file", res.data)

    def test_file_validation_rejects_empty_file(self):
        empty = SimpleUploadedFile("empty.txt", b"", content_type="text/plain")
        res = self.client.post(
            reverse("job-list-create"),
            {"country": "India", "jd_file": empty},
            format="multipart",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_job_removes_db_and_file(self):
        uploaded = SimpleUploadedFile("jd.txt", b"Title: Dev\nPython", content_type="text/plain")
        job = Job.objects.create(owner=self.user, country="India", jd_file=uploaded, original_filename="jd.txt")
        file_path = job.jd_file.path
        self.assertTrue(os.path.exists(file_path))

        Candidate.objects.create(
            job=job,
            name="Test Person",
            profile_url="https://example.com/p/1",
            headline="Dev",
            skills=["Python"],
            match_percent=80.0,
        )

        res = self.client.delete(reverse("job-detail-destroy", kwargs={"pk": job.id}))
        self.assertEqual(res.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Job.objects.filter(pk=job.id).exists())
        self.assertFalse(Candidate.objects.filter(job_id=job.id).exists())
        self.assertFalse(os.path.exists(file_path))

    def test_candidates_filtering_ordering_and_patch_mark(self):
        uploaded = SimpleUploadedFile("jd.txt", b"Python", content_type="text/plain")
        job = Job.objects.create(owner=self.user, country="India", jd_file=uploaded, status=Job.STATUS_DONE)
        c1 = Candidate.objects.create(
            job=job,
            name="Alice",
            profile_url="https://example.com/alice",
            headline="Python Dev",
            company="Acme",
            location="Bengaluru, India",
            skills=["Python"],
            summary="Backend developer.",
            source="MockDirectory",
            match_percent=75.0,
            marked=False,
        )
        c2 = Candidate.objects.create(
            job=job,
            name="Bob",
            profile_url="https://example.com/bob",
            skills=["Python", "Django"],
            match_percent=92.5,
            marked=False,
        )

        expected_keys = {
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
        }

        # Default ordering is -match_percent and exact whitelisted keys
        res = self.client.get(reverse("job-candidates", kwargs={"pk": job.id}))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertEqual([c["name"] for c in res.data], ["Bob", "Alice"])
        for row in res.data:
            self.assertEqual(set(row.keys()), expected_keys)

        # GET /api/candidates/<id>/ returns whitelisted profile
        detail_res = self.client.get(reverse("candidate-detail-mark", kwargs={"pk": c1.id}))
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(set(detail_res.data.keys()), expected_keys)
        self.assertEqual(detail_res.data["company"], "Acme")

        # PATCH mark endpoint updates marked only
        patch_res = self.client.patch(
            reverse("candidate-detail-mark", kwargs={"pk": c1.id}),
            {"marked": True, "name": "HackedName", "company": "EvilCorp"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_200_OK)
        c1.refresh_from_db()
        self.assertTrue(c1.marked)
        self.assertEqual(c1.name, "Alice")
        self.assertEqual(c1.company, "Acme")

        # Filter ?marked=true
        filtered = self.client.get(reverse("job-candidates", kwargs={"pk": job.id}) + "?marked=true")
        self.assertEqual(filtered.status_code, status.HTTP_200_OK)
        self.assertEqual(len(filtered.data), 1)
        self.assertEqual(filtered.data[0]["id"], c1.id)

    def test_csv_with_extra_pii_columns_never_leaks(self):
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as csv_file:
            csv_file.write(
                "name,profile_url,headline,company,location,skills,summary,email,phone,salary\n"
                "Priya Nair,https://example.com/priya,Senior Dev,FinStack,Mumbai,Python;Django,"
                "Contact priya@private.com or +91 98765 43210,priya@private.com,+91 98765 43210,40LPA\n"
            )
            csv_path = csv_file.name

        try:
            with override_settings(CANDIDATE_SOURCE="csv", CANDIDATE_CSV_PATH=csv_path):
                uploaded = SimpleUploadedFile("jd.txt", b"Title: Senior Dev\nPython, Django", content_type="text/plain")
                create_res = self.client.post(
                    reverse("job-list-create"),
                    {"country": "India", "jd_file": uploaded},
                    format="multipart",
                )
                self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)
                job_id = create_res.data["id"]

                cand_res = self.client.get(reverse("job-candidates", kwargs={"pk": job_id}))
                self.assertEqual(cand_res.status_code, status.HTTP_200_OK)
                self.assertEqual(len(cand_res.data), 1)
                person = cand_res.data[0]
                self.assertNotIn("email", person)
                self.assertNotIn("phone", person)
                self.assertNotIn("salary", person)
                self.assertNotIn("priya@private.com", person["summary"])
                self.assertNotIn("98765", person["summary"])
                self.assertEqual(person["source"], "CSV")
        finally:
            if os.path.exists(csv_path):
                os.remove(csv_path)
