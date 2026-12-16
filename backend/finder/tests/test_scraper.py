import http.server
import json
import os
import tempfile
import threading
import time
from io import StringIO
from unittest.mock import patch

import responses
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings

User = get_user_model()
from finder.models import Candidate, Job
from finder.services.sources.scrape_source import ScrapeSource, merge_duplicate_candidates
from finder.services.sources.scrapers.generic_adapter import GenericPageAdapter
from finder.services.sources.scrapers.github_adapter import GitHubAdapter
from finder.services.sources.scrapers.safety import (
    RobotsDisallowedError,
    SafeHttpClient,
    ScraperBlockedError,
    is_blocked_host,
    validate_url,
)
from finder.tasks import process_job


class _FixtureHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/robots.txt":
            body = b"User-agent: *\nDisallow: /private/\nAllow: /\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return

        if self.path.startswith("/search") and "page=1" in self.path:
            html = """
            <html><body>
              <div class="card">
                <span class="name">Aarav Sharma</span>
                <a class="link" href="/profiles/aarav">Profile</a>
                <span class="headline">Senior Python Engineer</span>
                <span class="company">CloudScale</span>
                <span class="location">Bengaluru, India</span>
                <span class="skill">Python</span>
                <span class="skill">Django</span>
                <p class="summary">Backend engineer. Email: aarav@private.com</p>
              </div>
            </body></html>
            """.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path.startswith("/search") and "page=2" in self.path:
            html = """
            <html><body>
              <div class="card">
                <span class="name">Priya Nair</span>
                <a class="link" href="/profiles/priya">Profile</a>
                <span class="headline">Django Developer</span>
                <span class="company">FinStack</span>
                <span class="location">Mumbai, India</span>
                <span class="skill">Django</span>
                <span class="skill">PostgreSQL</span>
                <p class="summary">API builder.</p>
              </div>
            </body></html>
            """.encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html)
            return

        if self.path.startswith("/private/"):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"secret")
            return

        self.send_response(404)
        self.end_headers()


class ScraperTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_allowlist_blocklist_and_redirect_refusal(self):
        self.assertTrue(is_blocked_host("linkedin.com"))
        self.assertTrue(is_blocked_host("www.linkedin.com"))
        self.assertTrue(is_blocked_host("in.LINKEDIN.com"))
        self.assertTrue(is_blocked_host("licdn.com"))
        self.assertTrue(is_blocked_host("lnkd.in"))
        self.assertFalse(is_blocked_host("www.linkedin.com.evil.com"))

        allowed = {"127.0.0.1", "api.github.com"}
        for bad_url in (
            "https://www.linkedin.com/in/someone",
            "https://linkedin.com/jobs",
            "https://in.linkedin.com/in/someone",
            "https://LINKEDIN.COM/in/x",
            "http://www.linkedin.com.evil.com/profile",
        ):
            with self.assertRaises(ScraperBlockedError):
                validate_url(bad_url, allowed)

    @responses.activate
    def test_redirect_to_linkedin_is_refused(self):
        responses.add(
            responses.GET,
            "https://directory.example.org/robots.txt",
            status=404,
        )
        responses.add(
            responses.GET,
            "https://directory.example.org/go",
            status=302,
            headers={"Location": "https://www.linkedin.com/in/someone"},
        )
        client = SafeHttpClient(allowed_domains={"directory.example.org"}, rate_limit_seconds=0, use_cache=False)
        with self.assertRaises(ScraperBlockedError):
            client.get("https://directory.example.org/go")

    def test_generic_adapter_pagination_robots_and_rate_limit(self):
        server = http.server.HTTPServer(("127.0.0.1", 0), _FixtureHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        try:
            base = f"http://127.0.0.1:{port}"
            target = {
                "name": "LocalFixtureDir",
                "enabled": True,
                "render_js": False,
                "base_url": base,
                "search_url": f"{base}/search?q={{query}}&location={{country}}&page={{page}}",
                "max_pages": 2,
                "selectors": {
                    "item": ".card",
                    "name": ".name",
                    "profile_link": "a.link",
                    "headline": ".headline",
                    "company": ".company",
                    "location": ".location",
                    "skills": ".skill",
                    "summary": ".summary",
                },
            }
            client = SafeHttpClient(allowed_domains={"127.0.0.1"}, rate_limit_seconds=0.05, use_cache=False)
            t0 = time.monotonic()
            adapter = GenericPageAdapter(target=target, client=client)
            found, stats = adapter.search("Python", ["Python", "Django"], "India")
            elapsed = time.monotonic() - t0

            self.assertEqual(len(found), 2)
            self.assertEqual(stats["found"], 2)
            self.assertEqual(found[0]["name"], "Aarav Sharma")
            self.assertEqual(found[1]["name"], "Priya Nair")
            self.assertGreaterEqual(elapsed, 0.1)  # robots.txt + 2 pages rate-limited

            # Disallowed path
            with self.assertRaises(RobotsDisallowedError):
                client.get(f"{base}/private/secret")
            self.assertEqual(client.skipped_by_robots, 1)
        finally:
            server.shutdown()
            server.server_close()

    @responses.activate
    def test_github_adapter_with_mocked_responses(self):
        responses.add(
            responses.GET,
            "https://api.github.com/search/users",
            json={"items": [{"login": "ananyadev", "html_url": "https://github.com/ananyadev"}]},
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/users/ananyadev",
            json={
                "login": "ananyadev",
                "name": "Ananya Verma",
                "html_url": "https://github.com/ananyadev",
                "company": "@CloudScale",
                "location": "Bengaluru, India",
                "bio": "Python & Django developer",
            },
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/users/ananyadev/repos",
            json=[{"language": "Python"}, {"language": "TypeScript"}],
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/users/ananyadev/social_accounts",
            json=[{"provider": "linkedin", "url": "https://www.linkedin.com/in/ananya-verma/?trk=gh"}],
            status=200,
        )

        client = SafeHttpClient(allowed_domains={"api.github.com"}, rate_limit_seconds=0, use_cache=False)
        adapter = GitHubAdapter(client=client, token="test-token")
        found, stats = adapter.search("Python Developer", ["Python", "Django"], "India")

        self.assertEqual(stats["found"], 1)
        self.assertEqual(found[0]["name"], "Ananya Verma")
        self.assertEqual(found[0]["profile_url"], "https://www.linkedin.com/in/ananya-verma")
        self.assertEqual(found[0]["company"], "CloudScale")
        self.assertEqual(found[0]["skills"], ["Python", "TypeScript"])
        self.assertEqual(found[0]["source"], "GitHub")

    def test_adapter_failure_isolation_and_duplicate_merging(self):
        class FailingAdapter:
            name = "BrokenSource"

            def search(self, title, skills, country):
                raise RuntimeError("Upstream 503")

        class GoodAdapterA:
            name = "SourceA"

            def search(self, title, skills, country):
                return [
                    {
                        "name": "Rohan Verma",
                        "profile_url": "https://example.com/rohan",
                        "headline": "Python Dev",
                        "skills": ["Python"],
                        "source": "SourceA",
                    }
                ], {"found": 1, "skipped_by_robots": 0, "errors": []}

        class GoodAdapterB:
            name = "SourceB"

            def search(self, title, skills, country):
                return [
                    {
                        "name": "Rohan Verma",
                        "profile_url": "https://example.com/rohan/",
                        "headline": "Python Dev",
                        "skills": ["Django"],
                        "company": "TechCorp",
                        "source": "SourceB",
                    }
                ], {"found": 1, "skipped_by_robots": 0, "errors": []}

        src = ScrapeSource(adapters=[FailingAdapter(), GoodAdapterA(), GoodAdapterB()])
        results = src.search("Python Dev", ["Python", "Django"], "India")

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["skills"], ["Python", "Django"])
        self.assertEqual(results[0]["company"], "TechCorp")
        self.assertEqual(src.last_source_log["BrokenSource"]["errors"], ["Upstream 503"])
        self.assertEqual(src.last_source_log["SourceA"]["found"], 1)

        # Also test merge by (name, headline)
        merged = merge_duplicate_candidates(
            [
                {"name": "A", "profile_url": "https://a.com/1", "headline": "Dev", "skills": ["Py"]},
                {"name": "A", "profile_url": "https://b.com/2", "headline": "Dev", "skills": ["Go"]},
            ]
        )
        self.assertEqual(len(merged), 1)
        self.assertEqual(merged[0]["skills"], ["Py", "Go"])

    @responses.activate
    def test_full_process_job_with_scrape_source_and_purge_command(self):
        responses.add(
            responses.GET,
            "https://api.github.com/search/users",
            json={"items": [{"login": "kavyadev", "html_url": "https://github.com/kavyadev"}]},
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/users/kavyadev",
            json={
                "login": "kavyadev",
                "name": "Kavya Nair",
                "html_url": "https://github.com/kavyadev",
                "company": "DataPulse",
                "location": "Pune, India",
                "bio": "Reach me at kavya@secret.io or +91 98765 43210",
            },
            status=200,
        )
        responses.add(
            responses.GET,
            "https://api.github.com/users/kavyadev/repos",
            json=[{"language": "Python"}],
            status=200,
        )

        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(
                MEDIA_ROOT=tmp_media,
                CANDIDATE_SOURCE="scrape",
                SCRAPE_TARGETS_PATH="/nonexistent/scrape_targets.yaml",
                SCRAPER_RATE_LIMIT_SECONDS=0,
                ANTHROPIC_API_KEY="",
            ):
                user = User.objects.create_user(username="scrape_u", password="StrongPass123!")
                jd = SimpleUploadedFile("jd.txt", b"Title: Python Engineer\nPython", content_type="text/plain")
                job = Job.objects.create(owner=user, country="India", jd_file=jd, original_filename="jd.txt")
                process_job(job.id)
                job.refresh_from_db()

                self.assertEqual(job.status, Job.STATUS_DONE)
                self.assertIn("GitHub", job.source_log)
                c = Candidate.objects.get(job=job)
                self.assertEqual(c.name, "Kavya Nair")
                self.assertNotIn("kavya@secret.io", c.summary)
                self.assertNotIn("98765", c.summary)

                out = StringIO()
                call_command("purge_candidates", job_id=job.id, stdout=out)
                self.assertIn("Deleted 1 candidate(s)", out.getvalue())
                self.assertEqual(Candidate.objects.filter(job=job).count(), 0)

    def test_scrape_targets_yaml_has_no_enabled_linkedin_targets(self):
        import yaml
        from django.conf import settings

        yaml_path = settings.SCRAPE_TARGETS_PATH
        if not os.path.exists(yaml_path):
            return
        with open(yaml_path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        for target in data.get("targets") or []:
            base_url = (target.get("base_url") or "").lower()
            search_url = (target.get("search_url") or "").lower()
            self.assertNotIn("linkedin.com", base_url)
            self.assertNotIn("linkedin.com", search_url)
            self.assertNotIn("licdn.com", base_url)
            self.assertNotIn("lnkd.in", base_url)

    def test_location_filter_and_keep_unknown_location(self):
        base_target = {
            "name": "LocTest",
            "enabled": True,
            "base_url": "https://directory.example.org",
            "location_filter": ["India", "Bengaluru", "Mumbai"],
            "keep_unknown_location": True,
        }
        sample_candidates = [
            {"name": "A", "profile_url": "https://directory.example.org/a", "location": "Bengaluru, India"},
            {"name": "B", "profile_url": "https://directory.example.org/b", "location": "Berlin, Germany"},
            {"name": "C", "profile_url": "https://directory.example.org/c", "location": ""},
        ]

        # keep_unknown_location = True -> keeps A and C (2 kept, 1 dropped, 1 unknown)
        adapter_keep = GenericPageAdapter(target=base_target)
        kept_list, stats_keep = adapter_keep._apply_location_filter(sample_candidates)
        self.assertEqual([c["name"] for c in kept_list], ["A", "C"])
        self.assertEqual(stats_keep["kept"], 2)
        self.assertEqual(stats_keep["dropped_by_location"], 1)
        self.assertEqual(stats_keep["unknown_location"], 1)

        # keep_unknown_location = False -> keeps only A (1 kept, 2 dropped, 1 unknown)
        target_strict = dict(base_target, keep_unknown_location=False)
        adapter_strict = GenericPageAdapter(target=target_strict)
        strict_list, stats_strict = adapter_strict._apply_location_filter(sample_candidates)
        self.assertEqual([c["name"] for c in strict_list], ["A"])
        self.assertEqual(stats_strict["kept"], 1)
        self.assertEqual(stats_strict["dropped_by_location"], 2)
        self.assertEqual(stats_strict["unknown_location"], 1)

        # ScrapeSource records these counts in source_log
        class MockLocAdapter:
            name = "LocTest"
            def search(self, title, skills, country):
                return kept_list, {
                    "found": len(kept_list),
                    "kept": stats_keep["kept"],
                    "dropped_by_location": stats_keep["dropped_by_location"],
                    "unknown_location": stats_keep["unknown_location"],
                    "skipped_by_robots": 0,
                    "errors": [],
                }

        src = ScrapeSource(adapters=[MockLocAdapter()])
        src.search("Python", ["Python"], "India")
        self.assertEqual(src.last_source_log["LocTest"]["kept"], 2)
        self.assertEqual(src.last_source_log["LocTest"]["dropped_by_location"], 1)
        self.assertEqual(src.last_source_log["LocTest"]["unknown_location"], 1)
