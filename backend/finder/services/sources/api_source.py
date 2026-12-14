import os
from django.conf import settings
from .base import CandidateSource


class ApiSource(CandidateSource):
    """
    Documented stub for a licensed or official candidate sourcing API
    (e.g. an ATS database API, talent data provider, or permitted search API).

    Configure via environment variables:
      - CANDIDATE_API_URL: Base URL of the sourcing API endpoint.
      - CANDIDATE_API_KEY: Bearer/API key for authentication.

    Note: Do NOT use this to scrape websites or automate logins against
    platforms whose Terms of Service prohibit automated collection.
    """

    def __init__(self, api_url: str | None = None, api_key: str | None = None):
        self.api_url = api_url or getattr(settings, "CANDIDATE_API_URL", "") or os.getenv("CANDIDATE_API_URL", "")
        self.api_key = api_key or getattr(settings, "CANDIDATE_API_KEY", "") or os.getenv("CANDIDATE_API_KEY", "")

    def search(self, title: str, skills: list[str], country: str) -> list[dict]:
        if not self.api_url or not self.api_key:
            raise NotImplementedError(
                "ApiSource is a stub. Set CANDIDATE_API_URL and CANDIDATE_API_KEY "
                "and implement the HTTP client call in ApiSource.search()."
            )

        # Example integration pattern (uncomment and adapt for your provider):
        # import requests
        # resp = requests.post(
        #     self.api_url,
        #     headers={"Authorization": f"Bearer {self.api_key}"},
        #     json={"title": title, "skills": skills, "country": country},
        #     timeout=15,
        # )
        # resp.raise_for_status()
        # return [
        #     {
        #         "name": item["name"],
        #         "profile_url": item["profile_url"],
        #         "headline": item.get("headline", ""),
        #         "skills": item.get("skills", []),
        #     }
        #     for item in resp.json().get("results", [])
        # ]
        raise NotImplementedError(
            "ApiSource.search() must be implemented for your licensed sourcing API provider."
        )
