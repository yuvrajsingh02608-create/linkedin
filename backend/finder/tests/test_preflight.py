import http.server
import os
import tempfile
import threading
from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase


class _PreflightFixtureHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/robots.txt":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"User-agent: *\nDisallow: /disallowed/\nAllow: /\n")
            return

        if self.path == "/allowed":
            body = (
                b"<html><body>"
                b"<div class='card'><span class='name'>Aarav</span>"
                b"<a class='link' href='/p/1'>Profile</a>"
                b"<p class='headline'>Python Dev aarav@private.com +91 98765 43210</p></div>"
                b"<a href='/terms'>Terms of Service</a>"
                b"<a href='/privacy'>Privacy Policy</a>"
                b"</body></html>"
            )
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path == "/disallowed/page":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"hidden")
            return

        if self.path == "/login-wall":
            self.send_response(302)
            self.send_header("Location", "/login")
            self.end_headers()
            return

        if self.path == "/captcha":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"<html><body>Please verify you are human</body></html>")
            return

        if self.path == "/rate429":
            self.send_response(429)
            self.end_headers()
            self.wfile.write(b"Too Many Requests")
            return

        self.send_response(404)
        self.end_headers()


class PreflightScrapeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = http.server.HTTPServer(("127.0.0.1", 0), _PreflightFixtureHandler)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    def test_refuses_linkedin_with_zero_network_calls(self):
        with patch("requests.get") as mock_get:
            with self.assertRaises(CommandError):
                call_command("preflight_scrape", "https://www.linkedin.com/in/someone", stderr=StringIO())
            mock_get.assert_not_called()

    def test_allowed_page_save_html_terms_and_pii_warning(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved_path = os.path.join(tmp, "saved.html")
            out = StringIO()
            call_command(
                "preflight_scrape",
                f"{self.base}/allowed",
                save_html=saved_path,
                targets_file="/nonexistent/targets.yaml",
                stdout=out,
            )
            output = out.getvalue()
            self.assertIn("robots.txt check: ALLOWED", output)
            self.assertIn("HTTP status: 200", output)
            self.assertIn(f"{self.base}/terms", output)
            self.assertIn(f"{self.base}/privacy", output)
            self.assertIn("cannot judge legal terms for you", output)
            self.assertIn("WARNING: Page contains email or phone-like strings", output)
            self.assertIn("PASS: Preflight succeeded", output)
            self.assertTrue(os.path.exists(saved_path))

    def test_robots_disallow_stops(self):
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("preflight_scrape", f"{self.base}/disallowed/page", stdout=out, stderr=StringIO())
        self.assertIn("BLOCKED by robots.txt", out.getvalue())

    def test_login_wall_redirect_stops(self):
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("preflight_scrape", f"{self.base}/login-wall", stdout=out, stderr=StringIO())
        self.assertIn("BLOCKED by site (login redirect)", out.getvalue())

    def test_captcha_text_stops(self):
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("preflight_scrape", f"{self.base}/captcha", stdout=out, stderr=StringIO())
        self.assertIn("BLOCKED by site", out.getvalue())

    def test_429_stops(self):
        out = StringIO()
        with self.assertRaises(CommandError):
            call_command("preflight_scrape", f"{self.base}/rate429", stdout=out, stderr=StringIO())
        self.assertIn("BLOCKED by site", out.getvalue())

    def test_offline_html_selectors_and_pii_masking(self):
        with tempfile.TemporaryDirectory() as tmp:
            html_path = os.path.join(tmp, "dir.html")
            yaml_path = os.path.join(tmp, "targets.yaml")
            with open(html_path, "w", encoding="utf-8") as f:
                f.write(
                    "<html><body>"
                    "<div class='dev-card'>"
                    "<span class='dev-name'>Priya Nair</span>"
                    "<a class='profile-url' href='/profiles/priya'>View</a>"
                    "<span class='dev-headline'>Python Dev priya@private.com +91 98765 43210</span>"
                    "<span class='dev-company'>FinStack</span>"
                    "<span class='dev-location'>Bengaluru, India</span>"
                    "<span class='dev-skill'>Python</span><span class='dev-skill'>Django</span>"
                    "</div></body></html>"
                )
            with open(yaml_path, "w", encoding="utf-8") as f:
                f.write(
                    "targets:\n"
                    "  - name: 'OfflineTestDir'\n"
                    "    enabled: true\n"
                    "    base_url: 'https://directory.example.org'\n"
                    "    selectors:\n"
                    "      item: '.dev-card'\n"
                    "      name: '.dev-name'\n"
                    "      profile_link: 'a.profile-url'\n"
                    "      headline: '.dev-headline'\n"
                    "      company: '.dev-company'\n"
                    "      location: '.dev-location'\n"
                    "      skills: '.dev-skill'\n"
                )

            out = StringIO()
            call_command(
                "preflight_scrape",
                html_file=html_path,
                target_name="OfflineTestDir",
                targets_file=yaml_path,
                stdout=out,
            )
            output = out.getvalue()
            self.assertIn("Priya Nair", output)
            self.assertIn("https://directory.example.org/profiles/priya", output)
            self.assertIn("FinStack", output)
            self.assertIn("Bengaluru, India", output)
            self.assertNotIn("priya@private.com", output)
            self.assertNotIn("98765", output)
            self.assertIn("PASS: Offline selector check complete", output)
