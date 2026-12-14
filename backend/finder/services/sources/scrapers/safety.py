import hashlib
import logging
import os
import time
from dataclasses import dataclass
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Hard blocklist: LinkedIn and its associated domains are ALWAYS refused.
BLOCKED_DOMAINS = ("linkedin.com", "licdn.com", "lnkd.in")

CHALLENGE_MARKERS = (
    "verify you are human",
    "cf-turnstile",
    "g-recaptcha",
    "hcaptcha",
    "access denied",
    "unusual traffic",
)


class ScraperBlockedError(ValueError):
    """Raised when a URL targets a blocked or non-allowlisted domain, or triggers a challenge."""


class RobotsDisallowedError(PermissionError):
    """Raised when robots.txt disallows fetching the target path."""


class RequestCapReachedError(RuntimeError):
    """Raised when SCRAPER_MAX_REQUESTS_PER_JOB is exceeded."""


def normalize_host(host: str | None) -> str:
    return (host or "").strip().lower().rstrip(".")


def is_blocked_host(host: str | None) -> bool:
    """Return True if host is in BLOCKED_DOMAINS or a subdomain of any blocked domain."""
    norm = normalize_host(host)
    if not norm:
        return True
    for blocked in BLOCKED_DOMAINS:
        if norm == blocked or norm.endswith("." + blocked):
            return True
    return False


def is_allowlisted_host(host: str | None, allowed_domains: set[str]) -> bool:
    norm = normalize_host(host)
    if not norm:
        return False
    norm_allowed = {normalize_host(d) for d in allowed_domains if normalize_host(d)}
    return norm in norm_allowed


def validate_url(url: str, allowed_domains: set[str]) -> str:
    """
    Validate URL scheme, hard blocklist (LinkedIn), and explicit domain allowlist.
    Raises ScraperBlockedError if refused.
    """
    if not url or not isinstance(url, str):
        raise ScraperBlockedError("Empty or invalid URL.")
    parsed = urlparse(url.strip())
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ScraperBlockedError(f"Unsupported URL scheme or missing host: {url}")

    host = normalize_host(parsed.hostname)
    if is_blocked_host(host):
        raise ScraperBlockedError(f"Refused blocked domain '{host}': {url}")
    if not is_allowlisted_host(host, allowed_domains):
        raise ScraperBlockedError(f"Refused domain not in allowlist '{host}': {url}")
    return url.strip()


@dataclass
class FetchResult:
    url: str
    status_code: int
    text: str
    from_cache: bool = False


class SafeHttpClient:
    """
    Polite, compliant HTTP client for public candidate sources:
    - Enforces hard blocklist (LinkedIn) & explicit domain allowlist on initial URLs and every redirect hop
    - Checks and caches robots.txt per domain
    - Uses honest User-Agent with SCRAPER_CONTACT_EMAIL
    - Enforces per-domain rate limit, exponential backoff on 429/5xx, and per-job request cap
    - Caches fetched pages for 24 hours
    - Stops immediately on 401/403 or CAPTCHA/challenge markers
    """

    CACHE_TTL_SECONDS = 86400  # 24 hours
    MAX_REDIRECTS = 5

    def __init__(
        self,
        allowed_domains: set[str],
        rate_limit_seconds: float | None = None,
        max_requests_per_job: int | None = None,
        contact_email: str | None = None,
        use_cache: bool = True,
    ):
        self.allowed_domains = {normalize_host(d) for d in allowed_domains if normalize_host(d)}
        self.rate_limit_seconds = (
            rate_limit_seconds
            if rate_limit_seconds is not None
            else float(getattr(settings, "SCRAPER_RATE_LIMIT_SECONDS", os.getenv("SCRAPER_RATE_LIMIT_SECONDS", "1.0")))
        )
        self.max_requests_per_job = (
            max_requests_per_job
            if max_requests_per_job is not None
            else int(getattr(settings, "SCRAPER_MAX_REQUESTS_PER_JOB", os.getenv("SCRAPER_MAX_REQUESTS_PER_JOB", "20")))
        )
        self.contact_email = (
            contact_email
            or getattr(settings, "SCRAPER_CONTACT_EMAIL", "")
            or os.getenv("SCRAPER_CONTACT_EMAIL", "admin@example.com")
        )
        self.use_cache = use_cache
        self.request_count = 0
        self.skipped_by_robots = 0
        self._last_request_by_domain: dict[str, float] = {}
        self._robots_cache: dict[str, RobotFileParser | None] = {}

    @property
    def user_agent(self) -> str:
        return f"TalentFinderBot/1.0 (+mailto:{self.contact_email})"

    def _cache_key(self, prefix: str, url: str) -> str:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return f"tf_scraper:{prefix}:{digest}"

    def _apply_rate_limit(self, host: str) -> None:
        if self.rate_limit_seconds <= 0:
            return
        last = self._last_request_by_domain.get(host)
        if last is not None:
            elapsed = time.monotonic() - last
            if elapsed < self.rate_limit_seconds:
                time.sleep(self.rate_limit_seconds - elapsed)
        self._last_request_by_domain[host] = time.monotonic()

    def _increment_request_cap(self) -> None:
        if self.request_count >= self.max_requests_per_job:
            raise RequestCapReachedError(
                f"Reached SCRAPER_MAX_REQUESTS_PER_JOB ({self.max_requests_per_job})."
            )
        self.request_count += 1

    def _get_robots_parser(self, url: str) -> RobotFileParser | None:
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        host = normalize_host(parsed.hostname)
        if host in self._robots_cache:
            return self._robots_cache[host]

        robots_url = f"{base}/robots.txt"
        cache_key = self._cache_key("robots", robots_url)
        cached_txt = cache.get(cache_key) if self.use_cache else None

        if cached_txt is None:
            self._apply_rate_limit(host)
            self._increment_request_cap()
            try:
                resp = requests.get(
                    robots_url,
                    headers={"User-Agent": self.user_agent},
                    timeout=10,
                    allow_redirects=False,
                )
                if resp.status_code == 200:
                    cached_txt = resp.text
                else:
                    cached_txt = ""
            except requests.RequestException:
                cached_txt = ""
            if self.use_cache:
                cache.set(cache_key, cached_txt, self.CACHE_TTL_SECONDS)

        if not cached_txt:
            self._robots_cache[host] = None
            return None

        rp = RobotFileParser()
        rp.parse(cached_txt.splitlines())
        self._robots_cache[host] = rp
        return rp

    def is_allowed_by_robots(self, url: str) -> bool:
        rp = self._get_robots_parser(url)
        if rp is None:
            return True
        return rp.can_fetch(self.user_agent, url)

    def get(
        self,
        url: str,
        headers: dict[str, str] | None = None,
        check_robots: bool = True,
    ) -> FetchResult:
        current_url = validate_url(url, self.allowed_domains)

        if self.use_cache:
            cached = cache.get(self._cache_key("page", current_url))
            if cached is not None:
                return FetchResult(url=current_url, status_code=200, text=cached, from_cache=True)

        if check_robots and not self.is_allowed_by_robots(current_url):
            self.skipped_by_robots += 1
            raise RobotsDisallowedError(f"Disallowed by robots.txt: {current_url}")

        req_headers = {"User-Agent": self.user_agent}
        if headers:
            req_headers.update(headers)

        for hop in range(self.MAX_REDIRECTS + 1):
            current_url = validate_url(current_url, self.allowed_domains)
            host = normalize_host(urlparse(current_url).hostname)

            resp = None
            for attempt in range(3):
                self._apply_rate_limit(host)
                self._increment_request_cap()
                resp = requests.get(
                    current_url,
                    headers=req_headers,
                    timeout=15,
                    allow_redirects=False,
                )
                if resp.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                    backoff = max(self.rate_limit_seconds, 0.05) * (2 ** attempt)
                    time.sleep(backoff)
                    continue
                break

            assert resp is not None

            # Handle redirects manually so every hop is checked against blocklist & allowlist
            if resp.status_code in (301, 302, 303, 307, 308):
                location = resp.headers.get("Location")
                if not location:
                    raise ScraperBlockedError(f"Redirect without Location header from {current_url}")
                next_url = urljoin(current_url, location)
                current_url = validate_url(next_url, self.allowed_domains)
                if check_robots and not self.is_allowed_by_robots(current_url):
                    self.skipped_by_robots += 1
                    raise RobotsDisallowedError(f"Redirect target disallowed by robots.txt: {current_url}")
                if hop == self.MAX_REDIRECTS:
                    raise ScraperBlockedError(f"Too many redirects for {url}")
                continue

            if resp.status_code in (401, 403):
                raise ScraperBlockedError(f"Access denied ({resp.status_code}) at {current_url}; stopping.")

            resp.raise_for_status()

            lower_body = resp.text[:4000].lower()
            for marker in CHALLENGE_MARKERS:
                if marker in lower_body:
                    raise ScraperBlockedError(
                        f"Anti-bot/CAPTCHA challenge detected at {current_url}; stopping without bypass."
                    )

            if self.use_cache:
                cache.set(self._cache_key("page", current_url), resp.text, self.CACHE_TTL_SECONDS)

            return FetchResult(url=current_url, status_code=resp.status_code, text=resp.text)

        raise ScraperBlockedError(f"Redirect loop detected for {url}")
