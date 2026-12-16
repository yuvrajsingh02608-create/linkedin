import os
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import pytest
import responses

ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = ROOT / "backend"
sys.path.insert(0, str(BACKEND_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "talent_finder.settings")

import django
django.setup()

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from finder.models import Candidate, Job
from finder.services.sources.scrapers.safety import SafeHttpClient, ScraperBlockedError
from finder.tasks import process_job


@pytest.mark.parametrize(
    "bad_url",
    [
        "https://www.linkedin.com/in/someone",
        "https://linkedin.com/jobs",
        "https://in.linkedin.com/in/someone",
        "https://LINKEDIN.COM/in/x",
        "http://www.linkedin.com.evil.com",
    ],
)
def test_01_scraper_refuses_linkedin_and_non_allowlisted_urls_with_zero_network_calls(bad_url):
    client = SafeHttpClient(allowed_domains={"api.github.com", "directory.example.org"}, rate_limit_seconds=0, use_cache=False)
    with patch("requests.get") as mock_get:
        with pytest.raises(ScraperBlockedError):
            client.get(bad_url)
        mock_get.assert_not_called()


@responses.activate
def test_02_redirect_to_linkedin_is_refused_after_redirect():
    responses.add(responses.GET, "https://directory.example.org/robots.txt", status=404)
    responses.add(
        responses.GET,
        "https://directory.example.org/redirect",
        status=302,
        headers={"Location": "https://www.linkedin.com/in/someone"},
    )
    client = SafeHttpClient(allowed_domains={"directory.example.org"}, rate_limit_seconds=0, use_cache=False)
    with pytest.raises(ScraperBlockedError, match="Refused blocked domain"):
        client.get("https://directory.example.org/redirect")


def test_03_csv_linkedin_profile_url_is_stored_as_text_only_and_never_fetched():
    with tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, encoding="utf-8") as cf:
        cf.write(
            "name,profile_url,headline,company,location,skills,summary\n"
            "Audit Person,https://www.linkedin.com/in/someone,Python Dev,Acme,India,Python;Django,Public bio\n"
        )
        csv_path = cf.name

    outbound_calls = []

    def _fail_on_network(*args, **kwargs):
        outbound_calls.append((args, kwargs))
        raise AssertionError("Unexpected outbound network call!")

    try:
        with tempfile.TemporaryDirectory() as tmp_media:
            with override_settings(
                MEDIA_ROOT=tmp_media,
                CANDIDATE_SOURCE="csv",
                CANDIDATE_CSV_PATH=csv_path,
                ANTHROPIC_API_KEY="",
            ):
                with patch("urllib.request.urlopen", side_effect=_fail_on_network), \
                     patch("requests.Session.request", side_effect=_fail_on_network), \
                     patch("httpx.Client.request", side_effect=_fail_on_network):
                    user, _ = get_user_model().objects.get_or_create(username="block_test_u")
                    jd = SimpleUploadedFile("jd.txt", b"Title: Python Dev\nPython", content_type="text/plain")
                    job = Job.objects.create(owner=user, country="India", jd_file=jd, original_filename="jd.txt")
                    process_job(job.id)
                    job.refresh_from_db()
                    assert job.status == Job.STATUS_DONE
                    cand = Candidate.objects.get(job=job)
                    assert cand.profile_url == "https://www.linkedin.com/in/someone"
                    assert outbound_calls == []
                    job.jd_file.delete(save=False)
                    job.delete()
    finally:
        if os.path.exists(csv_path):
            os.remove(csv_path)


def test_04_api_source_without_key_fails_clearly_and_does_not_scrape():
    outbound_calls = []

    def _fail_on_network(*args, **kwargs):
        outbound_calls.append((args, kwargs))
        raise AssertionError("Unexpected outbound network call!")

    with tempfile.TemporaryDirectory() as tmp_media:
        with override_settings(
            MEDIA_ROOT=tmp_media,
            CANDIDATE_SOURCE="api",
            CANDIDATE_API_URL="",
            CANDIDATE_API_KEY="",
            ANTHROPIC_API_KEY="",
        ):
            with patch("urllib.request.urlopen", side_effect=_fail_on_network), \
                 patch("requests.Session.request", side_effect=_fail_on_network), \
                 patch("httpx.Client.request", side_effect=_fail_on_network):
                user, _ = get_user_model().objects.get_or_create(username="block_test_u")
                jd = SimpleUploadedFile("jd.txt", b"Title: Python Dev\nPython", content_type="text/plain")
                job = Job.objects.create(owner=user, country="India", jd_file=jd, original_filename="jd.txt")
                process_job(job.id)
                job.refresh_from_db()
                assert job.status == Job.STATUS_FAILED
                assert "ApiSource is a stub" in job.error_message
                assert outbound_calls == []
                job.jd_file.delete(save=False)
                job.delete()


def test_05_preflight_scrape_refuses_blocklisted_domain_with_zero_requests():
    from io import StringIO
    from django.core.management import call_command
    from django.core.management.base import CommandError

    with patch("requests.get") as mock_get:
        with pytest.raises(CommandError, match="Refused blocklisted domain"):
            call_command("preflight_scrape", "https://www.linkedin.com/in/someone", stderr=StringIO())
        mock_get.assert_not_called()
