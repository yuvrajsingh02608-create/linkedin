import os
from django.conf import settings
from .api_source import ApiSource
from .base import CandidateSource
from .csv_source import CsvSource
from .mock_source import MockSource
from .scrape_source import ScrapeSource


def get_candidate_source(source_name: str | None = None) -> CandidateSource:
    """Factory returning the configured CandidateSource instance."""
    name = (
        source_name
        or getattr(settings, "CANDIDATE_SOURCE", None)
        or os.getenv("CANDIDATE_SOURCE", "mock")
    ).strip().lower()

    if name == "mock":
        return MockSource()
    if name == "csv":
        return CsvSource()
    if name == "api":
        return ApiSource()
    if name == "scrape":
        return ScrapeSource()
    raise ValueError(f"Unknown CANDIDATE_SOURCE: {name!r}. Expected 'mock', 'csv', 'api', or 'scrape'.")
