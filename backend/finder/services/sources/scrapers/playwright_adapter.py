from urllib.parse import quote_plus, urlparse
from .generic_adapter import GenericPageAdapter
from .safety import RobotsDisallowedError, SafeHttpClient, normalize_host, validate_url


class PlaywrightAdapter:
    """
    Optional JS-rendered public page adapter for targets with render_js: true.
    Still enforces domain allowlist, LinkedIn blocklist, robots.txt, and rate limits.
    No login automation, no CAPTCHA solving, no stealth/fingerprint evasion.
    """

    def __init__(self, target: dict, client: SafeHttpClient | None = None):
        self.target = target
        self.name = target.get("name") or "PlaywrightTarget"
        base_host = normalize_host(urlparse(target.get("base_url", "")).hostname)
        allowed = {base_host} if base_host else set()
        self.client = client or SafeHttpClient(allowed_domains=allowed)
        self._parser = GenericPageAdapter(target=target, client=self.client)

    def search(self, title: str, skills: list[str], country: str) -> tuple[list[dict], dict]:
        stats = {"found": 0, "skipped_by_robots": 0, "errors": []}
        candidates: list[dict] = []

        try:
            from playwright.sync_api import sync_playwright
        except ImportError as exc:
            stats["errors"].append(f"Playwright not installed: {exc}")
            return candidates, stats

        base_url = self.target.get("base_url", "")
        search_tpl = self.target.get("search_url", "")
        max_pages = int(self.target.get("max_pages", 1))
        query = quote_plus(" ".join(([title] if title else []) + (skills or [])[:3]).strip() or "developer")
        loc = quote_plus(country or "")

        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                context = browser.new_context(user_agent=self.client.user_agent)
                page = context.new_page()

                for page_num in range(1, max_pages + 1):
                    url = search_tpl.format(query=query, country=loc, page=page_num)
                    try:
                        validate_url(url, self.client.allowed_domains)
                        if not self.client.is_allowed_by_robots(url):
                            self.client.skipped_by_robots += 1
                            raise RobotsDisallowedError(f"Disallowed by robots.txt: {url}")
                        self.client._apply_rate_limit(normalize_host(urlparse(url).hostname))
                        self.client._increment_request_cap()
                        page.goto(url, wait_until="networkidle", timeout=15000)
                        validate_url(page.url, self.client.allowed_domains)
                        html_text = page.content()
                        page_items = self._parser._parse_page(html_text, base_url=base_url)
                        if not page_items:
                            break
                        candidates.extend(page_items)
                    except Exception as exc:
                        stats["errors"].append(str(exc))
                        break

                browser.close()
        except Exception as exc:
            stats["errors"].append(str(exc))

        stats["found"] = len(candidates)
        stats["skipped_by_robots"] = self.client.skipped_by_robots
        return candidates, stats
