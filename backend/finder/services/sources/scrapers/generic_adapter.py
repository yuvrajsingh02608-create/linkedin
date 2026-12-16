from urllib.parse import quote_plus, urljoin, urlparse
from bs4 import BeautifulSoup
from .safety import RequestCapReachedError, RobotsDisallowedError, SafeHttpClient, normalize_host


class GenericPageAdapter:
    """
    Fetches and parses public HTML directory pages configured in scrape_targets.yaml
    using SafeHttpClient + BeautifulSoup.
    """

    def __init__(self, target: dict, client: SafeHttpClient | None = None):
        self.target = target
        self.name = target.get("name") or "GenericTarget"
        base_host = normalize_host(urlparse(target.get("base_url", "")).hostname)
        allowed = {base_host} if base_host else set()
        self.client = client or SafeHttpClient(allowed_domains=allowed)

    def _parse_page(self, html_text: str, base_url: str) -> list[dict]:
        selectors = self.target.get("selectors") or {}
        item_sel = selectors.get("item")
        if not item_sel:
            return []

        soup = BeautifulSoup(html_text, "html.parser")
        results: list[dict] = []
        for card in soup.select(item_sel):
            name_el = card.select_one(selectors.get("name", "")) if selectors.get("name") else None
            link_el = card.select_one(selectors.get("profile_link", "")) if selectors.get("profile_link") else None
            if not name_el or not link_el:
                continue

            href = (link_el.get("href") or "").strip()
            if not href:
                continue
            profile_url = urljoin(base_url, href)

            headline_el = card.select_one(selectors.get("headline", "")) if selectors.get("headline") else None
            company_el = card.select_one(selectors.get("company", "")) if selectors.get("company") else None
            location_el = card.select_one(selectors.get("location", "")) if selectors.get("location") else None
            summary_el = card.select_one(selectors.get("summary", "")) if selectors.get("summary") else None
            skill_els = card.select(selectors.get("skills", "")) if selectors.get("skills") else []

            skills = [el.get_text(strip=True) for el in skill_els if el.get_text(strip=True)]
            results.append(
                {
                    "name": name_el.get_text(" ", strip=True),
                    "profile_url": profile_url,
                    "headline": headline_el.get_text(" ", strip=True) if headline_el else "",
                    "company": company_el.get_text(" ", strip=True) if company_el else "",
                    "location": location_el.get_text(" ", strip=True) if location_el else "",
                    "skills": skills,
                    "summary": summary_el.get_text(" ", strip=True)[:300] if summary_el else "",
                    "source": self.name,
                }
            )
        return results

    def _apply_location_filter(self, candidates: list[dict]) -> tuple[list[dict], dict]:
        keywords = [
            str(k).strip().lower()
            for k in (self.target.get("location_filter") or [])
            if str(k).strip()
        ]
        keep_unknown = bool(self.target.get("keep_unknown_location", True))

        if not keywords:
            unknown = sum(1 for c in candidates if not (c.get("location") or "").strip())
            return candidates, {
                "kept": len(candidates),
                "dropped_by_location": 0,
                "unknown_location": unknown,
            }

        kept_list: list[dict] = []
        dropped = 0
        unknown = 0
        for cand in candidates:
            loc = (cand.get("location") or "").strip()
            if not loc:
                unknown += 1
                if keep_unknown:
                    kept_list.append(cand)
                else:
                    dropped += 1
                continue

            loc_lower = loc.lower()
            if any(kw in loc_lower for kw in keywords):
                kept_list.append(cand)
            else:
                dropped += 1

        return kept_list, {
            "kept": len(kept_list),
            "dropped_by_location": dropped,
            "unknown_location": unknown,
        }

    def search(self, title: str, skills: list[str], country: str) -> tuple[list[dict], dict]:
        stats = {
            "found": 0,
            "kept": 0,
            "dropped_by_location": 0,
            "unknown_location": 0,
            "skipped_by_robots": 0,
            "errors": [],
        }
        candidates: list[dict] = []

        base_url = self.target.get("base_url", "")
        search_tpl = self.target.get("search_url", "")
        max_pages = int(self.target.get("max_pages", 1))
        query = quote_plus(" ".join(([title] if title else []) + (skills or [])[:3]).strip() or "developer")
        loc = quote_plus(country or "")

        for page_num in range(1, max_pages + 1):
            url = search_tpl.format(query=query, country=loc, page=page_num)
            try:
                res = self.client.get(url)
                page_items = self._parse_page(res.text, base_url=base_url)
                if not page_items:
                    break
                candidates.extend(page_items)
            except RobotsDisallowedError as exc:
                stats["errors"].append(str(exc))
                continue
            except RequestCapReachedError as exc:
                stats["errors"].append(str(exc))
                break
            except Exception as exc:
                stats["errors"].append(str(exc))
                break

        filtered, loc_stats = self._apply_location_filter(candidates)
        stats.update(loc_stats)
        stats["found"] = len(filtered)
        stats["skipped_by_robots"] = self.client.skipped_by_robots
        return filtered, stats
