import json
import os
from urllib.parse import quote_plus
from django.conf import settings
from finder.services.link_builder import build_linkedin_search_url, normalize_profile_url
from .safety import RequestCapReachedError, RobotsDisallowedError, SafeHttpClient


class GitHubAdapter:
    """
    Uses the official GitHub REST API (api.github.com) to search public users
    by skills and location, then reads public profile details and top repo languages.
    """

    name = "GitHub"
    API_HOST = "api.github.com"

    def __init__(self, client: SafeHttpClient | None = None, token: str | None = None, max_users: int = 5):
        self.token = token if token is not None else (
            getattr(settings, "GITHUB_TOKEN", "") or os.getenv("GITHUB_TOKEN", "")
        )
        self.max_users = max_users
        self.client = client or SafeHttpClient(allowed_domains={self.API_HOST})

    def _headers(self) -> dict[str, str]:
        headers = {"Accept": "application/vnd.github+json"}
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    def search(self, title: str, skills: list[str], country: str) -> tuple[list[dict], dict]:
        stats = {"found": 0, "skipped_by_robots": 0, "errors": []}
        candidates: list[dict] = []

        query_parts = []
        if country:
            query_parts.append(f'location:"{country}"')
        for skill in (skills or [])[:3]:
            query_parts.append(f"language:{skill}")
        if not query_parts:
            query_parts.append(title or "developer")

        q = quote_plus(" ".join(query_parts))
        search_url = f"https://api.github.com/search/users?q={q}&per_page={self.max_users}"

        try:
            search_res = self.client.get(search_url, headers=self._headers(), check_robots=False)
            items = json.loads(search_res.text).get("items", [])[: self.max_users]
        except (RobotsDisallowedError, RequestCapReachedError, Exception) as exc:
            stats["errors"].append(str(exc))
            stats["skipped_by_robots"] = self.client.skipped_by_robots
            return candidates, stats

        for item in items:
            login = item.get("login")
            if not login:
                continue
            try:
                user_res = self.client.get(
                    f"https://api.github.com/users/{login}",
                    headers=self._headers(),
                    check_robots=False,
                )
                profile = json.loads(user_res.text)

                langs: list[str] = []
                try:
                    repos_res = self.client.get(
                        f"https://api.github.com/users/{login}/repos?sort=updated&per_page=5",
                        headers=self._headers(),
                        check_robots=False,
                    )
                    repos = json.loads(repos_res.text)
                    seen_l: set[str] = set()
                    for repo in repos:
                        lang = (repo.get("language") or "").strip()
                        if lang and lang.lower() not in seen_l:
                            langs.append(lang)
                            seen_l.add(lang.lower())
                except RequestCapReachedError:
                    raise
                except Exception:
                    pass

                linkedin_url = ""
                blog = (profile.get("blog") or "").strip()
                if "linkedin.com/in/" in blog.lower():
                    try:
                        linkedin_url = normalize_profile_url(blog if blog.startswith("http") else f"https://{blog}")
                    except ValueError:
                        linkedin_url = ""

                if not linkedin_url:
                    try:
                        social_res = self.client.get(
                            f"https://api.github.com/users/{login}/social_accounts",
                            headers=self._headers(),
                            check_robots=False,
                        )
                        for acct in json.loads(social_res.text):
                            acct_url = (acct.get("url") or "").strip()
                            if "linkedin.com/in/" in acct_url.lower():
                                try:
                                    linkedin_url = normalize_profile_url(acct_url)
                                    break
                                except ValueError:
                                    continue
                    except RequestCapReachedError:
                        raise
                    except Exception:
                        pass

                bio = (profile.get("bio") or "").strip()
                display_name = (profile.get("name") or login).strip()
                loc = (profile.get("location") or "").strip()
                fallback_linkedin_url = build_linkedin_search_url(
                    " ".join(part for part in [display_name, loc or country] if part)
                )
                candidates.append(
                    {
                        "name": display_name,
                        "profile_url": linkedin_url or fallback_linkedin_url,
                        "headline": bio[:120] if bio else f"{title or 'Developer'} on GitHub",
                        "company": (profile.get("company") or "").lstrip("@").strip(),
                        "location": loc,
                        "skills": langs,
                        "summary": bio[:300],
                        "source": self.name,
                    }
                )
            except RequestCapReachedError as exc:
                stats["errors"].append(str(exc))
                break
            except Exception as exc:
                stats["errors"].append(f"{login}: {exc}")

        stats["found"] = len(candidates)
        stats["skipped_by_robots"] = self.client.skipped_by_robots
        return candidates, stats
