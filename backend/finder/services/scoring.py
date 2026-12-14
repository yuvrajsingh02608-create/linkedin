import re

# Synonym normalization map: lowercase variant -> canonical lowercase skill
SKILL_SYNONYMS: dict[str, str] = {
    "js": "javascript",
    "ecmascript": "javascript",
    "ts": "typescript",
    "py": "python",
    "python3": "python",
    "drf": "django rest framework",
    "django rest": "django rest framework",
    "react.js": "react",
    "reactjs": "react",
    "node": "node.js",
    "nodejs": "node.js",
    "next": "next.js",
    "nextjs": "next.js",
    "vue.js": "vue",
    "vuejs": "vue",
    "postgres": "postgresql",
    "psql": "postgresql",
    "k8s": "kubernetes",
    "amazon web services": "aws",
    "google cloud": "gcp",
    "google cloud platform": "gcp",
    "ml": "machine learning",
    "dl": "deep learning",
    "tailwind": "tailwind css",
    "tailwindcss": "tailwind css",
    "ci cd": "ci/cd",
    "golang": "go",
}

TITLE_STOP_WORDS = {"and", "or", "the", "a", "an", "for", "of", "in", "with", "to"}


def normalize_skill(skill: str) -> str:
    """Normalize a skill name for case-insensitive and synonym-aware comparison."""
    cleaned = re.sub(r"\s+", " ", skill.strip().lower())
    return SKILL_SYNONYMS.get(cleaned, cleaned)


def _tokenize_title(title: str) -> set[str]:
    words = re.findall(r"[a-z0-9]+", title.lower())
    return {w for w in words if w not in TITLE_STOP_WORDS and len(w) > 1}


def compute_match_percent(
    jd_skills: list[str],
    candidate_skills: list[str],
    jd_title: str = "",
    candidate_headline: str = "",
) -> float:
    """
    Compute a weighted match percentage (0.0 to 100.0, rounded to 1 decimal).

    - Earlier skills in jd_skills carry slightly higher weight than later skills.
    - Skill matching is case-insensitive with synonym normalization.
    - A small bonus (up to 10 points) is added if the candidate headline contains
      words from the job title.
    """
    norm_jd_skills: list[str] = []
    seen_jd: set[str] = set()
    for s in jd_skills or []:
        ns = normalize_skill(str(s))
        if ns and ns not in seen_jd:
            norm_jd_skills.append(ns)
            seen_jd.add(ns)

    norm_cand_skills = {
        normalize_skill(str(s)) for s in (candidate_skills or []) if str(s).strip()
    }

    # Skill overlap (worth up to 90 points when title is present, or 100 if no title)
    title_words = _tokenize_title(jd_title)
    headline_words = _tokenize_title(candidate_headline)

    has_title_context = bool(title_words)
    max_skill_score = 90.0 if has_title_context else 100.0
    max_title_bonus = 10.0 if has_title_context else 0.0

    if not norm_jd_skills:
        skill_score = 0.0
    else:
        total_weight = 0.0
        matched_weight = 0.0
        n = len(norm_jd_skills)
        for idx, jd_skill in enumerate(norm_jd_skills):
            # Linearly decay weight from 1.5 (first skill) to 1.0 (last skill)
            weight = 1.5 - (0.5 * idx / max(n - 1, 1)) if n > 1 else 1.0
            total_weight += weight
            if jd_skill in norm_cand_skills:
                matched_weight += weight
        skill_score = (matched_weight / total_weight) * max_skill_score if total_weight > 0 else 0.0

    title_bonus = 0.0
    if has_title_context and headline_words:
        overlap = len(title_words & headline_words)
        title_bonus = (overlap / len(title_words)) * max_title_bonus

    total = min(100.0, max(0.0, skill_score + title_bonus))
    return round(total, 1)
