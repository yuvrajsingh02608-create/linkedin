import json
import tempfile
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient, APITestCase

from finder.models import Candidate, Job

User = get_user_model()


@override_settings(
    MEDIA_ROOT=tempfile.mkdtemp(),
    CELERY_TASK_ALWAYS_EAGER=True,
    CANDIDATE_SOURCE="mock",
)
class AuthAndOwnershipTests(APITestCase):
    def setUp(self):
        cache.clear()
        self.user_a = User.objects.create_user(
            username="alice", email="alice@example.com", password="StrongPass123!"
        )
        self.user_b = User.objects.create_user(
            username="bob", email="bob@example.com", password="StrongPass123!"
        )

    def test_register_validation_and_toggle(self):
        # Weak password rejected
        r_weak = self.client.post(
            reverse("auth-register"),
            {"username": "newu", "email": "new@example.com", "password": "123", "password2": "123"},
            format="json",
        )
        self.assertEqual(r_weak.status_code, status.HTTP_400_BAD_REQUEST)

        # Success
        r_ok = self.client.post(
            reverse("auth-register"),
            {
                "username": "charlie",
                "email": "charlie@example.com",
                "password": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )
        self.assertEqual(r_ok.status_code, status.HTTP_201_CREATED)
        charlie = User.objects.get(username="charlie")
        self.assertTrue(charlie.password.startswith("pbkdf2_"))
        self.assertNotIn("password", json.dumps(r_ok.data))

        # Duplicate username and duplicate email produce identical non-enumerating error
        r_dup_user = self.client.post(
            reverse("auth-register"),
            {
                "username": "alice",
                "email": "unique1@example.com",
                "password": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )
        r_dup_email = self.client.post(
            reverse("auth-register"),
            {
                "username": "unique_user",
                "email": "alice@example.com",
                "password": "StrongPass123!",
                "password2": "StrongPass123!",
            },
            format="json",
        )
        self.assertEqual(r_dup_user.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_dup_email.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(r_dup_user.data["detail"], r_dup_email.data["detail"])

        # ALLOW_REGISTRATION=False blocks registration
        with override_settings(ALLOW_REGISTRATION=False):
            r_off = self.client.post(
                reverse("auth-register"),
                {
                    "username": "disabled_u",
                    "email": "d@example.com",
                    "password": "StrongPass123!",
                    "password2": "StrongPass123!",
                },
                format="json",
            )
            self.assertEqual(r_off.status_code, status.HTTP_403_FORBIDDEN)

    def test_login_session_rotation_identical_errors_and_lockout(self):
        # Wrong username vs wrong password -> identical error text
        r_bad_user = self.client.post(
            reverse("auth-login"),
            {"username": "nonexistent", "password": "WrongPassword123!"},
            format="json",
        )
        r_bad_pw = self.client.post(
            reverse("auth-login"),
            {"username": "alice", "password": "WrongPassword123!"},
            format="json",
        )
        self.assertEqual(r_bad_user.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(r_bad_pw.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(r_bad_user.data["detail"], r_bad_pw.data["detail"])

        # Trigger lockout (5 failures total on this IP/username)
        for _ in range(3):
            self.client.post(
                reverse("auth-login"),
                {"username": "alice", "password": "WrongPassword123!"},
                format="json",
            )
        r_locked = self.client.post(
            reverse("auth-login"),
            {"username": "alice", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(r_locked.status_code, status.HTTP_429_TOO_MANY_REQUESTS)

        # Clear cache, verify login succeeds and rotates session
        cache.clear()
        self.client.get(reverse("auth-csrf"))
        old_key = self.client.session.session_key
        r_ok = self.client.post(
            reverse("auth-login"),
            {"username": "alice", "password": "StrongPass123!"},
            format="json",
        )
        self.assertEqual(r_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(r_ok.data["user"]["username"], "alice")
        self.assertNotIn("password", json.dumps(r_ok.data))
        self.assertNotEqual(self.client.session.session_key, old_key)

    def test_me_logout_and_change_password(self):
        # Logged out -> 401
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, status.HTTP_401_UNAUTHORIZED)

        self.client.force_authenticate(user=None)
        self.client.login(username="alice", password="StrongPass123!")

        r_me = self.client.get(reverse("auth-me"))
        self.assertEqual(r_me.status_code, status.HTTP_200_OK)
        self.assertEqual(r_me.data["user"]["username"], "alice")

        # Change password
        r_chg = self.client.post(
            reverse("auth-change-password"),
            {
                "old_password": "StrongPass123!",
                "new_password": "NewStrongPass456!",
                "new_password2": "NewStrongPass456!",
            },
            format="json",
        )
        self.assertEqual(r_chg.status_code, status.HTTP_200_OK)

        # Logout
        r_out = self.client.post(reverse("auth-logout"))
        self.assertEqual(r_out.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, status.HTTP_401_UNAUTHORIZED)

    def test_all_protected_endpoints_return_401_when_logged_out(self):
        endpoints = [
            ("get", reverse("auth-me")),
            ("post", reverse("auth-logout")),
            ("post", reverse("auth-change-password")),
            ("get", reverse("job-list-create")),
            ("post", reverse("job-list-create")),
            ("get", reverse("job-detail-destroy", kwargs={"pk": 1})),
            ("delete", reverse("job-detail-destroy", kwargs={"pk": 1})),
            ("get", reverse("job-candidates", kwargs={"pk": 1})),
            ("post", reverse("job-candidates", kwargs={"pk": 1})),
            ("post", reverse("job-candidates-bulk", kwargs={"pk": 1})),
            ("get", reverse("candidate-detail-mark", kwargs={"pk": 1})),
            ("patch", reverse("candidate-detail-mark", kwargs={"pk": 1})),
            ("delete", reverse("candidate-detail-mark", kwargs={"pk": 1})),
        ]
        for method, url in endpoints:
            res = getattr(self.client, method)(url)
            self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED, f"{method.upper()} {url} returned {res.status_code}")

    def test_ownership_isolation_returns_404(self):
        jd_b = SimpleUploadedFile("b.txt", b"Title: Dev\nPython", content_type="text/plain")
        job_b = Job.objects.create(owner=self.user_b, country="India", jd_file=jd_b, status=Job.STATUS_DONE)
        cand_b = Candidate.objects.create(
            job=job_b,
            name="Bob Cand",
            profile_url="https://example.com/bobc",
            match_percent=80.0,
            source="Manual (LinkedIn link)",
        )

        # Log in as Alice
        self.client.login(username="alice", password="StrongPass123!")

        # Alice's jobs list is empty
        self.assertEqual(self.client.get(reverse("job-list-create")).data, [])

        # Alice cannot read, delete, or add/edit/delete candidates on Bob's job (404)
        self.assertEqual(self.client.get(reverse("job-detail-destroy", kwargs={"pk": job_b.id})).status_code, 404)
        self.assertEqual(self.client.delete(reverse("job-detail-destroy", kwargs={"pk": job_b.id})).status_code, 404)
        self.assertEqual(self.client.get(reverse("job-candidates", kwargs={"pk": job_b.id})).status_code, 404)
        self.assertEqual(
            self.client.post(
                reverse("job-candidates", kwargs={"pk": job_b.id}),
                {"name": "X", "profile_url": "https://www.linkedin.com/in/x"},
                format="json",
            ).status_code,
            404,
        )
        self.assertEqual(self.client.get(reverse("candidate-detail-mark", kwargs={"pk": cand_b.id})).status_code, 404)
        self.assertEqual(
            self.client.patch(reverse("candidate-detail-mark", kwargs={"pk": cand_b.id}), {"marked": True}, format="json").status_code,
            404,
        )
        self.assertEqual(self.client.delete(reverse("candidate-detail-mark", kwargs={"pk": cand_b.id})).status_code, 404)

    def test_csrf_enforced_and_cookie_flags(self):
        csrf_client = APIClient(enforce_csrf_checks=True)
        csrf_client.get(reverse("auth-csrf"))
        csrf_token = csrf_client.cookies["csrftoken"].value

        # Login with CSRF token
        r_login = csrf_client.post(
            reverse("auth-login"),
            {"username": "alice", "password": "StrongPass123!"},
            format="json",
            HTTP_X_CSRFTOKEN=csrf_token,
        )
        self.assertEqual(r_login.status_code, status.HTTP_200_OK)

        # Create job without CSRF token -> 403
        jd = SimpleUploadedFile("a.txt", b"Title: Dev\nPython", content_type="text/plain")
        r_no_csrf = csrf_client.post(
            reverse("job-list-create"),
            {"country": "India", "jd_file": jd},
            format="multipart",
        )
        self.assertEqual(r_no_csrf.status_code, status.HTTP_403_FORBIDDEN)

        # Check session cookie flags
        session_cookie = csrf_client.cookies["sessionid"]
        self.assertTrue(session_cookie["httponly"])
        self.assertEqual(session_cookie["samesite"], "Lax")
