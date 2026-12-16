import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger(__name__)

# Curated catalog of common technical and domain skills for regex fallback
KNOWN_SKILLS = [
    "Python", "Django", "Django REST Framework", "FastAPI", "Flask",
    "JavaScript", "TypeScript", "React", "Next.js", "Vue", "Angular", "Node.js",
    "Java", "Spring Boot", "Kotlin", "Go", "Golang", "Rust", "C++", "C#", ".NET",
    "Ruby", "Rails", "PHP", "Laravel", "Swift",
    "SQL", "PostgreSQL", "MySQL", "SQLite", "MongoDB", "Redis", "Elasticsearch",
    "GraphQL", "REST API", "Microservices",
    "AWS", "GCP", "Azure", "Docker", "Kubernetes", "Terraform", "CI/CD", "Linux",
    "Git", "GitHub Actions", "Jenkins",
    "Celery", "RabbitMQ", "Kafka", "Spark", "Airflow", "dbt", "Snowflake",
    "Machine Learning", "Deep Learning", "PyTorch", "TensorFlow", "Scikit-learn",
    "NLP", "LLM", "Pandas", "NumPy", "Data Analysis", "Power BI", "Tableau",
    "HTML", "CSS", "Tailwind CSS", "Sass", "Webpack", "Vite",
    "Jest", "Pytest", "Playwright", "Cypress", "Selenium",
    "Figma", "Product Management", "Agile", "Scrum", "Jira",
    "Communication", "Leadership", "System Design",
]

TITLE_PATTERNS = [
    re.compile(r"(?:job\s*title|role|position|title)\s*[:\-]\s*(.+)", re.IGNORECASE),
    re.compile(r"we\s+are\s+(?:looking|hiring)\s+for\s+(?:a|an)\s+([A-Z][A-Za-z0-9\s/\-&]{2,60})", re.IGNORECASE),
]

LEADING_TITLE_FILLER_RE = re.compile(
    r"^(?:experienced|talented|skilled|passionate|motivated|strong|dynamic)\s+",
    re.IGNORECASE,
)
TRAILING_TITLE_CLAUSE_RE = re.compile(
    r"\s+(?:to\s+(?:design|build|develop|join|lead|work|create|manage|help)|who\s+|with\s+\d+|with\s+experience|for\s+our|in\s+our).*$",
    re.IGNORECASE,
)


def _clean_extracted_title(raw_title: str) -> str:
    cleaned = raw_title.strip().split("\n")[0]
    cleaned = re.split(r"\s{2,}|\|", cleaned)[0].strip(" .,-:#*")
    cleaned = LEADING_TITLE_FILLER_RE.sub("", cleaned).strip()
    cleaned = TRAILING_TITLE_CLAUSE_RE.sub("", cleaned).strip(" .,-:")
    return cleaned


def _extract_with_regex(jd_text: str) -> dict[str, Any]:
    """Fallback JD parser using regexes and a known-skills dictionary."""
    lines = [line.strip() for line in jd_text.splitlines() if line.strip()]
    title = ""

    for pattern in TITLE_PATTERNS:
        match = pattern.search(jd_text)
        if match:
            candidate_title = _clean_extracted_title(match.group(1))
            if 2 <= len(candidate_title) <= 80:
                title = candidate_title
                break

    if not title and lines:
        first_line = _clean_extracted_title(lines[0])
        if 2 <= len(first_line) <= 80:
            title = first_line
        else:
            title = "Software Engineer"

    if not title:
        title = "Open Role"

    found_skills: list[str] = []
    seen_lower: set[str] = set()

    for skill in KNOWN_SKILLS:
        # Word-boundary aware match for alphanumeric skills, substring for symbols like C++, .NET, C#
        if re.search(r"[^a-zA-Z0-9\s]", skill):
            pattern = re.compile(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", re.IGNORECASE)
        else:
            pattern = re.compile(r"\b" + re.escape(skill) + r"\b", re.IGNORECASE)

        if pattern.search(jd_text) and skill.lower() not in seen_lower:
            found_skills.append(skill)
            seen_lower.add(skill.lower())

    # Check common abbreviations
    abbrev_map = {
        r"\bjs\b": "JavaScript",
        r"\bts\b": "TypeScript",
        r"\bdrf\b": "Django REST Framework",
        r"\bk8s\b": "Kubernetes",
        r"\bpostgres\b": "PostgreSQL",
    }
    for pat, canonical in abbrev_map.items():
        if re.search(pat, jd_text, re.IGNORECASE) and canonical.lower() not in seen_lower:
            found_skills.append(canonical)
            seen_lower.add(canonical.lower())

    return {"title": title, "skills": found_skills[:20]}


def _extract_with_anthropic(jd_text: str, api_key: str) -> dict[str, Any]:
    """Use Anthropic Claude to extract structured title and skills from JD text."""
    import anthropic

    client = anthropic.Anthropic(api_key=api_key)
    prompt = (
        "Extract the job title and key skills from the following job description. "
        "Return ONLY valid JSON with the exact schema: "
        '{"title": "string", "skills": ["string", ...]}. '
        "Keep skills concise (1-3 words each, max 15 skills).\n\n"
        f"Job Description:\n{jd_text[:8000]}"
    )

    message = client.messages.create(
        model="claude-3-5-haiku-latest",
        max_tokens=512,
        messages=[{"role": "user", "content": prompt}],
    )
    content = "".join(
        block.text for block in message.content if getattr(block, "type", "") == "text"
    ).strip()

    # Strip markdown code fences if present
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.MULTILINE).strip()
    data = json.loads(content)

    title = str(data.get("title") or "").strip() or "Open Role"
    raw_skills = data.get("skills") or []
    skills = [str(s).strip() for s in raw_skills if str(s).strip()]
    return {"title": title[:255], "skills": skills[:20]}


def parse_jd(jd_text: str) -> dict[str, Any]:
    """
    Parse job description text to extract {"title": str, "skills": [str]}.
    Uses Anthropic API if ANTHROPIC_API_KEY is configured, with regex fallback.
    """
    api_key = os.getenv("ANTHROPIC_API_KEY", "").strip()
    if api_key:
        try:
            return _extract_with_anthropic(jd_text, api_key)
        except Exception as exc:
            logger.warning("Anthropic JD parsing failed, falling back to regex parser: %s", exc)

    return _extract_with_regex(jd_text)
