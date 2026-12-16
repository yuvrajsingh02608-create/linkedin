import os
import yaml
from django.conf import settings
from .base import CandidateSource
from .scrapers.generic_adapter import GenericPageAdapter
from .scrapers.github_adapter import GitHubAdapter
from .scrapers.playwright_adapter import PlaywrightAdapter


def load_scrape_targets(path: str | None = None) -> list[dict]:
    targets_path = path or getattr(settings, "SCRAPE_TARGETS_PATH", "") or os.getenv("SCRAPE_TARGETS_PATH", "")
    if not targets_path or not os.path.exists(targets_path):
        return []
    with open(targets_path, "r", encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    targets = data.get("targets") or []
    return [t for t in targets if isinstance(t, dict) and t.get("enabled") is True]


def merge_duplicate_candidates(candidates: list[dict]) -> list[dict]:
    """
    Merge duplicate candidates by normalized profile_url and by (name, headline),
    combining skills lists without duplicates.
    """
    merged: list[dict] = []
    by_url: dict[str, int] = {}
    by_name_headline: dict[tuple[str, str], int] = {}

    for cand in candidates:
        url_key = (cand.get("profile_url") or "").strip().rstrip("/").lower()
        nh_key = (
            (cand.get("name") or "").strip().lower(),
            (cand.get("headline") or "").strip().lower(),
        )

        existing_idx = None
        if url_key and url_key in by_url:
            existing_idx = by_url[url_key]
        elif nh_key[0] and nh_key in by_name_headline:
            existing_idx = by_name_headline[nh_key]

        if existing_idx is not None:
            existing = merged[existing_idx]
            existing_skills = list(existing.get("skills") or [])
            seen = {s.lower() for s in existing_skills}
            for s in cand.get("skills") or []:
                if s.lower() not in seen:
                    existing_skills.append(s)
                    seen.add(s.lower())
            existing["skills"] = existing_skills
            for field in ("company", "location", "summary", "headline"):
                if not existing.get(field) and cand.get(field):
                    existing[field] = cand[field]
            continue

        idx = len(merged)
        merged.append(dict(cand))
        if url_key:
            by_url[url_key] = idx
        if nh_key[0]:
            by_name_headline[nh_key] = idx

    return merged


class ScrapeSource(CandidateSource):
    """
    Public-only multi-adapter candidate source (GitHub REST API + enabled
    scrape_targets.yaml adapters). Never connects to LinkedIn.
    """

    def __init__(
        self,
        targets_path: str | None = None,
        enable_github: bool | None = None,
        adapters: list | None = None,
    ):
        self.targets_path = targets_path
        if enable_github is not None:
            self.enable_github = enable_github
        else:
            self.enable_github = getattr(settings, "SCRAPER_ENABLE_GITHUB", True)
        self._custom_adapters = adapters
        self.last_source_log: dict[str, dict] = {}

    def _build_adapters(self) -> list:
        if self._custom_adapters is not None:
            return self._custom_adapters
        adapters = []
        if self.enable_github:
            adapters.append(GitHubAdapter())
        for target in load_scrape_targets(self.targets_path):
            if target.get("render_js"):
                adapters.append(PlaywrightAdapter(target=target))
            else:
                adapters.append(GenericPageAdapter(target=target))
        return adapters

    def search(self, title: str, skills: list[str], country: str) -> list[dict]:
        all_candidates: list[dict] = []
        source_log: dict[str, dict] = {}

        for adapter in self._build_adapters():
            adapter_name = getattr(adapter, "name", adapter.__class__.__name__)
            try:
                found, stats = adapter.search(title=title, skills=skills, country=country)
                all_candidates.extend(found)
                source_log[adapter_name] = {
                    "found": int(stats.get("found", len(found))),
                    "kept": int(stats.get("kept", len(found))),
                    "dropped_by_location": int(stats.get("dropped_by_location", 0)),
                    "unknown_location": int(stats.get("unknown_location", 0)),
                    "skipped_by_robots": int(stats.get("skipped_by_robots", 0)),
                    "errors": list(stats.get("errors") or []),
                }
            except Exception as exc:
                # One failing adapter must never fail the job
                source_log[adapter_name] = {
                    "found": 0,
                    "skipped_by_robots": 0,
                    "errors": [str(exc)],
                }

        self.last_source_log = source_log
        return merge_duplicate_candidates(all_candidates)
