import csv
import os
from django.conf import settings
from .base import CandidateSource


class CsvSource(CandidateSource):
    """
    Reads candidates from a local CSV file configured via CANDIDATE_CSV_PATH.

    Allowed CSV columns: name, profile_url, headline, company, location, skills, summary.
    Any other CSV columns (e.g. email, phone, salary) are ignored.
    """

    def __init__(self, csv_path: str | None = None):
        self.csv_path = csv_path or getattr(settings, "CANDIDATE_CSV_PATH", "") or os.getenv("CANDIDATE_CSV_PATH", "")

    def search(self, title: str, skills: list[str], country: str) -> list[dict]:
        if not self.csv_path:
            raise ValueError("CANDIDATE_CSV_PATH is not configured for CsvSource.")
        if not os.path.exists(self.csv_path):
            raise FileNotFoundError(f"Candidate CSV file not found at: {self.csv_path}")

        candidates: list[dict] = []
        with open(self.csv_path, mode="r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            for row in reader:
                name = (row.get("name") or "").strip()
                profile_url = (row.get("profile_url") or "").strip()
                if not name or not profile_url:
                    continue
                headline = (row.get("headline") or "").strip()
                company = (row.get("company") or "").strip()
                location = (row.get("location") or "").strip()
                summary = (row.get("summary") or "").strip()
                raw_skills = row.get("skills") or ""
                sep = ";" if ";" in raw_skills else ","
                cand_skills = [s.strip() for s in raw_skills.split(sep) if s.strip()]
                candidates.append(
                    {
                        "name": name,
                        "profile_url": profile_url,
                        "headline": headline,
                        "company": company,
                        "location": location,
                        "skills": cand_skills,
                        "summary": summary,
                        "source": "CSV",
                    }
                )
        return candidates
