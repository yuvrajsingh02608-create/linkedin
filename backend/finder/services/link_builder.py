import re
from urllib.parse import parse_qsl, quote_plus, urlencode, urlparse, urlunparse

TRACKING_PARAMS = {
    "trk", "trkinfo", "lipi", "lici", "refid", "miniprofileurn",
    "fbclid", "gclid", "mc_cid", "mc_eid", "originalreferer",
}


def build_search_query(title: str, skills: list[str], country: str) -> str:
    """Build a human-editable boolean search query from JD title, top 4 skills, and country."""
    parts: list[str] = []
    clean_title = (title or "").strip()
    if clean_title:
        parts.append(f'"{clean_title}"')

    top_skills = [str(s).strip() for s in (skills or []) if str(s).strip()][:4]
    if top_skills:
        skill_terms = [f'"{s}"' if " " in s else s for s in top_skills]
        if len(skill_terms) == 1:
            parts.append(skill_terms[0])
        else:
            parts.append("(" + " OR ".join(skill_terms) + ")")

    clean_country = (country or "").strip()
    if clean_country:
        parts.append(f'"{clean_country}"' if " " in clean_country else clean_country)

    return " AND ".join(parts)


def build_linkedin_search_url(query: str) -> str:
    """Build a plain-text LinkedIn people search URL for the user's own browser."""
    return f"https://www.linkedin.com/search/results/people/?keywords={quote_plus((query or '').strip())}"


def build_google_search_url(query: str) -> str:
    """Build a plain-text Google search URL targeting public profiles."""
    q = f"site:linkedin.com/in {(query or '').strip()}".strip()
    return f"https://www.google.com/search?q={quote_plus(q)}"


def normalize_profile_url(raw_url: str) -> str:
    """
    Validate and normalize a profile URL (strip tracking params & fragments).
    Accepts linkedin.com/in/... or any valid http/https URL. Never fetches it.
    """
    url = (raw_url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Profile URL must be a valid http:// or https:// URL.")

    host = (parsed.hostname or "").lower()
    path = parsed.path or ""

    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        if not re.match(r"^/in/[^/]+", path, re.IGNORECASE):
            raise ValueError("LinkedIn profile URLs must be in the format https://www.linkedin.com/in/<username>.")
        # Strip all query/fragment tracking parameters and trailing slash for LinkedIn profile links
        clean_path = path.rstrip("/")
        return urlunparse(("https", host, clean_path, "", "", ""))

    # For other https/http URLs, strip known tracking query params
    kept_params = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if k.lower() not in TRACKING_PARAMS and not k.lower().startswith("utm_")
    ]
    clean_query = urlencode(kept_params)
    return urlunparse((parsed.scheme.lower(), parsed.netloc.lower(), path.rstrip("/") or "/", "", clean_query, ""))
