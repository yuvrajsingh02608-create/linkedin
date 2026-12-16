import os
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
import yaml
from bs4 import BeautifulSoup
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from finder.services.profile_sanitizer import ProfileSanitizer
from finder.services.sources.scrape_source import load_scrape_targets
from finder.services.sources.scrapers.generic_adapter import GenericPageAdapter
from finder.services.sources.scrapers.safety import (
    SafeHttpClient,
    is_blocked_host,
    normalize_host,
)

BLOCK_TEXT_MARKERS = (
    "captcha",
    "verify you are human",
    "sign in to view",
    "cf-turnstile",
    "g-recaptcha",
    "hcaptcha",
)

LOGIN_PATH_MARKERS = ("login", "signin", "sign-in", "auth")


class Command(BaseCommand):
    help = "Preflight a public URL for scraping safety (max 3 requests) or test selectors offline with --html."

    def add_arguments(self, parser):
        parser.add_argument("url", nargs="?", default="", help="Target public URL to preflight.")
        parser.add_argument("--save-html", dest="save_html", default="", help="Save fetched HTML to this file.")
        parser.add_argument("--html", dest="html_file", default="", help="Test CSS selectors offline against saved HTML.")
        parser.add_argument("--target", dest="target_name", default="", help="Target name in scrape_targets.yaml for --html.")
        parser.add_argument("--targets-file", dest="targets_file", default="", help="Override scrape_targets.yaml path.")

    def _run_offline_html(self, html_file: str, base_url: str, target_name: str, targets_file: str):
        if not os.path.exists(html_file):
            raise CommandError(f"HTML file not found: {html_file}")

        targets_path = targets_file or getattr(settings, "SCRAPE_TARGETS_PATH", "")
        all_targets = []
        if targets_path and os.path.exists(targets_path):
            with open(targets_path, "r", encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            all_targets = [t for t in (data.get("targets") or []) if isinstance(t, dict)]

        target = None
        if target_name:
            for t in all_targets:
                if (t.get("name") or "").lower() == target_name.lower():
                    target = t
                    break
            if not target:
                raise CommandError(f"Target '{target_name}' not found in {targets_path}")
        elif all_targets:
            target = all_targets[0]
        else:
            raise CommandError("No targets found in scrape_targets.yaml to test selectors.")

        with open(html_file, "r", encoding="utf-8", errors="replace") as f:
            html_text = f.read()

        effective_base = base_url or target.get("base_url") or "https://example.org"
        adapter = GenericPageAdapter(target=target)
        raw_rows = adapter._parse_page(html_text, base_url=effective_base)
        sanitizer = ProfileSanitizer()

        self.stdout.write(f"Offline selector test using target: {target.get('name')} ({len(raw_rows)} row(s))")
        self.stdout.write("Name | Profile Link | Headline | Company | Location | Skills")
        self.stdout.write("-" * 80)
        for row in raw_rows:
            clean = sanitizer.sanitize(row, default_source=target.get("name", ""))
            skills_str = ", ".join(clean["skills"])
            self.stdout.write(
                f"{clean['name']} | {clean['profile_url']} | {clean['headline']} | "
                f"{clean['company']} | {clean['location']} | {skills_str}"
            )
        self.stdout.write("PASS: Offline selector check complete (emails/phones masked by ProfileSanitizer).")

    def handle(self, *args, **options):
        html_file = options.get("html_file", "").strip()
        url = (options.get("url") or "").strip()

        if html_file:
            self._run_offline_html(
                html_file=html_file,
                base_url=url,
                target_name=options.get("target_name", "").strip(),
                targets_file=options.get("targets_file", "").strip(),
            )
            return

        if not url:
            raise CommandError("Provide a target URL or --html <file>.")

        parsed = urlparse(url)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise CommandError(f"Invalid URL: {url}")

        host = normalize_host(parsed.hostname)
        # 1. Hard blocklist check with zero network calls
        if is_blocked_host(host):
            self.stderr.write(f"FAIL: Refused blocklisted domain '{host}'.")
            raise CommandError(f"Refused blocklisted domain: {host}")

        client = SafeHttpClient(
            allowed_domains={host},
            max_requests_per_job=3,
            use_cache=False,
        )
        self.stdout.write(f"User-Agent: {client.user_agent}")

        # 2. Fetch /robots.txt once
        robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
        client._apply_rate_limit(host)
        client._increment_request_cap()
        try:
            robots_resp = requests.get(
                robots_url,
                headers={"User-Agent": client.user_agent},
                timeout=10,
                allow_redirects=False,
            )
            robots_txt = robots_resp.text if robots_resp.status_code == 200 else ""
        except requests.RequestException as exc:
            self.stderr.write(f"FAIL: Could not fetch robots.txt: {exc}")
            raise CommandError(f"Could not fetch robots.txt: {exc}")

        if robots_txt:
            rp = RobotFileParser()
            rp.parse(robots_txt.splitlines())
            if not rp.can_fetch(client.user_agent, url):
                self.stdout.write("BLOCKED by robots.txt")
                self.stderr.write("FAIL: Target path is disallowed by robots.txt.")
                raise CommandError("BLOCKED by robots.txt")
        self.stdout.write(f"robots.txt check: ALLOWED ({robots_url})")

        # 3. Fetch target page once (at most 1 redirect hop within remaining 3-request cap)
        current_url = url
        resp = None
        for _ in range(2):
            client._apply_rate_limit(host)
            client._increment_request_cap()
            try:
                resp = requests.get(
                    current_url,
                    headers={"User-Agent": client.user_agent},
                    timeout=15,
                    allow_redirects=False,
                )
            except requests.RequestException as exc:
                self.stderr.write(f"FAIL: Request error: {exc}")
                raise CommandError(f"Request error: {exc}")

            if resp.status_code in (301, 302, 303, 307, 308):
                loc = resp.headers.get("Location", "")
                next_url = urljoin(current_url, loc)
                next_host = normalize_host(urlparse(next_url).hostname)
                if is_blocked_host(next_host):
                    self.stdout.write("BLOCKED by site")
                    raise CommandError(f"Redirected to blocklisted domain: {next_host}")
                if any(m in urlparse(next_url).path.lower() for m in LOGIN_PATH_MARKERS):
                    self.stdout.write("BLOCKED by site (login redirect)")
                    raise CommandError(f"BLOCKED by site: redirected to login URL {next_url}")
                current_url = next_url
                continue
            break

        assert resp is not None
        self.stdout.write(f"HTTP status: {resp.status_code}")

        if resp.status_code in (401, 403, 429):
            self.stdout.write("BLOCKED by site")
            raise CommandError(f"BLOCKED by site (HTTP {resp.status_code})")

        if resp.status_code >= 400:
            raise CommandError(f"FAIL: HTTP {resp.status_code}")

        lower_body = resp.text.lower()
        for marker in BLOCK_TEXT_MARKERS:
            if marker in lower_body:
                self.stdout.write("BLOCKED by site")
                raise CommandError(f"BLOCKED by site (detected '{marker}')")

        # 4. Find terms / privacy policy links
        soup = BeautifulSoup(resp.text, "html.parser")
        legal_links = []
        for a in soup.find_all("a", href=True):
            href = a["href"].strip()
            text = a.get_text(" ", strip=True).lower()
            if any(k in href.lower() or k in text for k in ("terms", "tos", "privacy")):
                legal_links.append(urljoin(current_url, href))

        if legal_links:
            self.stdout.write("Terms / Privacy links found:")
            for link in dict.fromkeys(legal_links):
                self.stdout.write(f"  - {link}")
        else:
            self.stdout.write("Terms / Privacy links found: (none detected on page)")
        self.stdout.write(
            "Reminder: You must read the site's Terms of Service and Privacy Policy yourself — "
            "this tool cannot judge legal terms for you."
        )

        # 5. Warn if page contains emails or phone numbers
        plain_text = soup.get_text(" ", strip=True)
        sanitizer = ProfileSanitizer()
        has_email = bool(sanitizer.EMAIL_RE.search(plain_text))
        has_phone = bool(
            sanitizer.PHONE_INTL_RE.search(plain_text)
            or sanitizer.PHONE_FMT_RE.search(plain_text)
            or sanitizer.PHONE_RAW_RE.search(plain_text)
        )
        if has_email or has_phone:
            self.stdout.write(
                "WARNING: Page contains email or phone-like strings. "
                "Confirmed: ProfileSanitizer will strip them before saving any Candidate."
            )

        # 6. Save HTML if requested
        save_html = options.get("save_html", "").strip()
        if save_html:
            parent_dir = os.path.dirname(os.path.abspath(save_html))
            os.makedirs(parent_dir, exist_ok=True)
            with open(save_html, "w", encoding="utf-8") as f:
                f.write(resp.text)
            self.stdout.write(f"Saved HTML to: {save_html}")

        # 7. Allowlist check & PASS summary
        enabled_targets = load_scrape_targets(options.get("targets_file", "").strip() or None)
        allowlisted_hosts = {
            normalize_host(urlparse(t.get("base_url", "")).hostname)
            for t in enabled_targets
        }
        in_allowlist = host in allowlisted_hosts
        self.stdout.write(
            f"Allowlist status: {'Already in scrape_targets.yaml' if in_allowlist else f'Needs to be added to scrape_targets.yaml ({host})'}"
        )
        self.stdout.write(f"PASS: Preflight succeeded for {url} ({client.request_count} request(s) used).")
