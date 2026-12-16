import http.server
import os
import sys
import tempfile
import threading
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "talent_finder.settings")

import django
django.setup()

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from finder.models import Job
from finder.services.sources.scrape_source import ScrapeSource
from finder.services.sources.scrapers.generic_adapter import GenericPageAdapter
from finder.services.sources.scrapers.safety import SafeHttpClient
from finder.tasks import process_job

recorded_hosts: list[str] = []


def _record_url(url: str) -> None:
    if not url:
        return
    parsed = urlparse(str(url))
    if parsed.hostname:
        recorded_hosts.append(f"backend:{parsed.hostname.lower()}")


import urllib.request
_orig_urlopen = urllib.request.urlopen


def _wrapped_urlopen(url, *args, **kwargs):
    target = getattr(url, "full_url", url)
    _record_url(target)
    return _orig_urlopen(url, *args, **kwargs)


urllib.request.urlopen = _wrapped_urlopen

import requests
_orig_req = requests.Session.request


def _wrapped_req(self, method, url, *args, **kwargs):
    _record_url(url)
    return _orig_req(self, method, url, *args, **kwargs)


requests.Session.request = _wrapped_req

import httpx
_orig_httpx = httpx.Client.request


def _wrapped_httpx(self, method, url, *args, **kwargs):
    _record_url(url)
    return _orig_httpx(self, method, url, *args, **kwargs)


httpx.Client.request = _wrapped_httpx


class _LocalAuditHandler(http.server.BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass

    def do_GET(self):
        if self.path == "/robots.txt":
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"User-agent: *\nAllow: /\n")
            return
        if self.path.startswith("/search"):
            html = (
                b"<html><body><div class='card'><span class='name'>Audit Dev</span>"
                b"<a class='link' href='/p/1'>Link</a><span class='headline'>Python Dev</span>"
                b"<span class='skill'>Python</span></div></body></html>"
            )
            self.send_response(200)
            self.end_headers()
            self.wfile.write(html)
            return
        self.send_response(404)
        self.end_headers()


def main() -> None:
    cache.clear()
    User = get_user_model()
    audit_user, _ = User.objects.get_or_create(username="audit_runner")
    with tempfile.TemporaryDirectory() as tmp_media:
        # 1. MockSource
        with override_settings(MEDIA_ROOT=tmp_media, CANDIDATE_SOURCE="mock", ANTHROPIC_API_KEY=""):
            f1 = SimpleUploadedFile("jd_mock.txt", b"Job Title: Python Dev\nPython, Django", content_type="text/plain")
            j1 = Job.objects.create(owner=audit_user, country="India", jd_file=f1, original_filename="jd_mock.txt")
            process_job(j1.id)
            assert Job.objects.get(pk=j1.id).status == Job.STATUS_DONE
            j1.jd_file.delete(save=False)
            j1.delete()

        # 2. CsvSource (with a linkedin.com URL stored as plain text only)
        with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as cf:
            cf.write(
                "name,profile_url,headline,company,location,skills,summary\n"
                "Audit User,https://www.linkedin.com/in/audit-user,Python Dev,Acme,India,Python;Django,Public bio\n"
            )
            csv_path = cf.name

        try:
            with override_settings(
                MEDIA_ROOT=tmp_media,
                CANDIDATE_SOURCE="csv",
                CANDIDATE_CSV_PATH=csv_path,
                ANTHROPIC_API_KEY="",
            ):
                f2 = SimpleUploadedFile("jd_csv.txt", b"Job Title: Python Dev\nPython, Django", content_type="text/plain")
                j2 = Job.objects.create(owner=audit_user, country="India", jd_file=f2, original_filename="jd_csv.txt")
                process_job(j2.id)
                assert Job.objects.get(pk=j2.id).status == Job.STATUS_DONE
                j2.jd_file.delete(save=False)
                j2.delete()
        finally:
            if os.path.exists(csv_path):
                os.remove(csv_path)

        # 3. ScrapeSource against local fixture HTTP server
        server = http.server.HTTPServer(("127.0.0.1", 0), _LocalAuditHandler)
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            base = f"http://127.0.0.1:{port}"
            target = {
                "name": "LocalAuditDir",
                "enabled": True,
                "render_js": False,
                "base_url": base,
                "search_url": f"{base}/search?q={{query}}&page={{page}}",
                "max_pages": 1,
                "selectors": {
                    "item": ".card",
                    "name": ".name",
                    "profile_link": "a.link",
                    "headline": ".headline",
                    "skills": ".skill",
                },
            }
            client = SafeHttpClient(allowed_domains={"127.0.0.1"}, rate_limit_seconds=0, use_cache=False)
            adapter = GenericPageAdapter(target=target, client=client)
            src = ScrapeSource(adapters=[adapter])
            found = src.search("Python Dev", ["Python"], "India")
            assert len(found) == 1
        finally:
            server.shutdown()
            server.server_close()

    audit_file = ROOT / "qa" / "network_audit.txt"
    unique_hosts = sorted(set(recorded_hosts))
    lines = ["# Backend Outbound Hostnames (MockSource + CsvSource + ScrapeSource local fixture)"]
    if unique_hosts:
        lines.extend(unique_hosts)
    else:
        lines.append("(none)")
    audit_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    for host in unique_hosts:
        assert "linkedin" not in host and "licdn" not in host and "lnkd.in" not in host, f"Blocked host contacted: {host}"


if __name__ == "__main__":
    main()
