import random
import re
from .base import CandidateSource

FIRST_NAMES_BY_REGION = {
    "india": [
        "Aarav", "Ananya", "Rohan", "Priya", "Vikram", "Neha", "Siddharth",
        "Kavya", "Aditya", "Meera", "Arjun", "Divya", "Karthik", "Sneha",
        "Rahul", "Pooja", "Nikhil", "Riya", "Varun", "Ishita", "Pranav", "Shreya",
    ],
    "default": [
        "Alex", "Maya", "Liam", "Sophia", "Ethan", "Olivia", "Noah", "Emma",
        "Lucas", "Ava", "Daniel", "Chloe", "Oliver", "Mia", "Samuel", "Grace",
        "Benjamin", "Zoe", "Henry", "Hannah", "Leo", "Elena",
    ],
}

LAST_NAMES_BY_REGION = {
    "india": [
        "Sharma", "Patel", "Verma", "Iyer", "Nair", "Reddy", "Kulkarni",
        "Mehta", "Gupta", "Bhat", "Desai", "Joshi", "Rao", "Malhotra",
        "Choudhary", "Menon", "Kapoor", "Agarwal", "Banerjee", "Singh",
    ],
    "default": [
        "Johnson", "Smith", "Williams", "Brown", "Taylor", "Miller", "Wilson",
        "Moore", "Anderson", "Thomas", "Jackson", "White", "Harris", "Martin",
        "Clark", "Lewis", "Walker", "Hall", "Young", "King",
    ],
}

EXTRA_SKILLS = [
    "Python", "Django", "React", "TypeScript", "JavaScript", "PostgreSQL",
    "Docker", "Kubernetes", "AWS", "Redis", "Celery", "REST API", "GraphQL",
    "Git", "CI/CD", "Linux", "Node.js", "Next.js", "Tailwind CSS", "Pytest",
]

COMPANIES = [
    "TechCorp", "CloudScale", "DataPulse", "FinStack", "NexaLabs",
    "ByteForge", "Veloce Systems", "Aether AI", "",
]

CITIES_BY_REGION = {
    "india": [
        "Bengaluru, India", "Hyderabad, India", "Pune, India",
        "Mumbai, India", "Gurugram, India", "Chennai, India", "India",
    ],
    "default": [
        "San Francisco, United States", "London, United Kingdom",
        "Toronto, Canada", "Singapore", "Berlin, Germany", "Remote",
    ],
}

HEADLINE_TEMPLATES = [
    "Senior {title} | {top_skills}",
    "{title} at {company} | {top_skills}",
    "Lead {title} • Building scalable systems",
    "{title} | {location} | {top_skills}",
    "Full-Stack Engineer | {top_skills}",
    "Software Engineer specializing in {top_skills}",
    "Staff {title} | Cloud & Distributed Systems",
]

SUMMARY_TEMPLATES = [
    "Public profile of a {title} with experience in {top_skills}. Focused on reliable backend and full-stack delivery.",
    "Software professional working on {top_skills}. Passionate about clean architecture, testing, and scalable systems.",
    "Builder & engineer experienced with {top_skills}. Open to collaborating on high-impact engineering teams.",
    "",
]


class MockSource(CandidateSource):
    """Generates 15 to 30 realistic mock candidates with public profile fields."""

    def search(self, title: str, skills: list[str], country: str) -> list[dict]:
        rng = random.Random()
        count = rng.randint(15, 30)

        region = "india" if country.strip().lower() == "india" else "default"
        first_names = FIRST_NAMES_BY_REGION[region]
        last_names = LAST_NAMES_BY_REGION[region]
        cities = CITIES_BY_REGION[region]

        clean_title = title.strip() or "Software Engineer"
        jd_skills = [s.strip() for s in skills if s.strip()] or ["Python", "Django", "React", "SQL"]

        candidates: list[dict] = []
        used_names: set[str] = set()

        for i in range(count):
            for _ in range(10):
                name = f"{rng.choice(first_names)} {rng.choice(last_names)}"
                if name not in used_names:
                    used_names.add(name)
                    break
            else:
                name = f"{rng.choice(first_names)} {rng.choice(last_names)} {i + 1}"

            slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
            profile_url = f"https://example.com/profiles/{slug}-{rng.randint(100, 999)}"

            overlap_ratio = rng.uniform(0.2, 1.0)
            num_overlap = max(1, min(len(jd_skills), round(len(jd_skills) * overlap_ratio)))
            cand_skills = rng.sample(jd_skills, k=num_overlap)

            extra_pool = [s for s in EXTRA_SKILLS if s.lower() not in {cs.lower() for cs in cand_skills}]
            if extra_pool:
                cand_skills.extend(rng.sample(extra_pool, k=min(len(extra_pool), rng.randint(1, 4))))

            company = rng.choice(COMPANIES)
            location = rng.choice(cities) if region == "india" or not country else f"{country}"
            headline_title = clean_title if rng.random() < 0.65 else "Software Developer"
            template = rng.choice(HEADLINE_TEMPLATES)
            headline = template.format(
                title=headline_title,
                company=company or "TechCorp",
                location=location,
                top_skills=", ".join(cand_skills[:3]),
            )
            summary_tpl = rng.choice(SUMMARY_TEMPLATES)
            summary = (
                summary_tpl.format(
                    title=headline_title,
                    top_skills=", ".join(cand_skills[:4]),
                )
                if summary_tpl
                else ""
            )

            candidates.append(
                {
                    "name": name,
                    "profile_url": profile_url,
                    "headline": headline[:500],
                    "company": company,
                    "location": location,
                    "skills": cand_skills,
                    "summary": summary[:300],
                    "source": "MockDirectory",
                }
            )

        return candidates
