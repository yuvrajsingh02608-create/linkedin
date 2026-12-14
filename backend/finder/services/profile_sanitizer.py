import html
import re
from urllib.parse import urlparse


class ProfileSanitizer:
    """
    Sanitizes raw candidate dicts from any source to a strict whitelist of
    public professional profile fields.
    """

    ALLOWED_SOURCE_FIELDS = (
        "name",
        "profile_url",
        "headline",
        "company",
        "location",
        "skills",
        "summary",
        "source",
    )

    MAX_SUMMARY_LENGTH = 300

    HTML_TAG_RE = re.compile(r"<[^>]+>")
    EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
    PHONE_INTL_RE = re.compile(r"(?<!\w)\+\d{1,3}(?:[\s.-]?\(?\d{2,5}\)?){2,4}(?!\w)")
    PHONE_FMT_RE = re.compile(r"(?<!\w)(?:\(\d{2,4}\)\s?|\d{3}[\s.-])\d{3,4}[\s.-]?\d{4}(?!\w)")
    PHONE_RAW_RE = re.compile(r"\b\d{10,13}\b")
    WHITESPACE_RE = re.compile(r"\s+")

    def clean_text(self, value: object, max_length: int | None = None) -> str:
        """Strip HTML, emails, phone numbers, and normalize whitespace."""
        if value is None:
            return ""
        text = str(value)
        text = html.unescape(text)
        text = self.HTML_TAG_RE.sub(" ", text)
        text = self.EMAIL_RE.sub("", text)
        text = self.PHONE_INTL_RE.sub("", text)
        text = self.PHONE_FMT_RE.sub("", text)
        text = self.PHONE_RAW_RE.sub("", text)
        text = self.WHITESPACE_RE.sub(" ", text).strip()
        if max_length is not None and len(text) > max_length:
            text = text[:max_length].rstrip()
        return text

    def clean_url(self, value: object) -> str:
        if not value:
            return ""
        url = str(value).strip()
        parsed = urlparse(url)
        if parsed.scheme in ("http", "https") and parsed.netloc:
            return url[:500]
        return ""

    def sanitize(self, raw: dict, default_source: str = "") -> dict:
        """Return a dict containing ONLY the whitelisted public professional fields."""
        if not isinstance(raw, dict):
            raw = {}

        raw_skills = raw.get("skills") or []
        if isinstance(raw_skills, str):
            sep = ";" if ";" in raw_skills else ","
            raw_skills = [s for s in raw_skills.split(sep)]

        clean_skills: list[str] = []
        seen: set[str] = set()
        for item in raw_skills:
            cleaned = self.clean_text(item, max_length=100)
            if cleaned and cleaned.lower() not in seen:
                clean_skills.append(cleaned)
                seen.add(cleaned.lower())

        source_val = self.clean_text(raw.get("source") or default_source, max_length=100)

        return {
            "name": self.clean_text(raw.get("name"), max_length=255),
            "profile_url": self.clean_url(raw.get("profile_url")),
            "headline": self.clean_text(raw.get("headline"), max_length=500),
            "company": self.clean_text(raw.get("company"), max_length=255),
            "location": self.clean_text(raw.get("location"), max_length=255),
            "skills": clean_skills,
            "summary": self.clean_text(raw.get("summary"), max_length=self.MAX_SUMMARY_LENGTH),
            "source": source_val,
        }
