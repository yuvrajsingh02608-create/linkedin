import logging
import os
from celery import shared_task
from django.conf import settings
from django.db import transaction
from .models import Candidate, Job
from .services.jd_parser import parse_jd
from .services.link_builder import (
    build_google_search_url,
    build_linkedin_search_url,
    build_search_query,
)
from .services.profile_sanitizer import ProfileSanitizer
from .services.scoring import compute_match_percent
from .services.sources import get_candidate_source
from .services.text_extractor import extract_text_from_file

logger = logging.getLogger(__name__)


@shared_task(bind=True)
def process_job(self, job_id: int) -> None:
    """Extract JD text, parse title/skills, search candidate source, sanitize, score, and save."""
    try:
        job = Job.objects.get(pk=job_id)
    except Job.DoesNotExist:
        logger.error("Job %s does not exist.", job_id)
        return

    job.status = Job.STATUS_PROCESSING
    job.error_message = ""
    job.save(update_fields=["status", "error_message"])

    try:
        jd_text = extract_text_from_file(job.jd_file.path)
        if not jd_text:
            raise ValueError("Could not extract any readable text from the uploaded file.")

        parsed = parse_jd(jd_text)
        title = (parsed.get("title") or "").strip() or "Open Role"
        skills = [str(s).strip() for s in (parsed.get("skills") or []) if str(s).strip()]

        job.jd_text = jd_text
        job.title = title[:255]
        job.skills = skills
        search_query = build_search_query(job.title, job.skills, job.country)
        job.search_query = search_query[:500]
        job.linkedin_search_url = build_linkedin_search_url(search_query)[:1000]
        job.google_search_url = build_google_search_url(search_query)[:1000]
        job.save(
            update_fields=[
                "jd_text",
                "title",
                "skills",
                "search_query",
                "linkedin_search_url",
                "google_search_url",
            ]
        )

        source_name = (
            getattr(settings, "CANDIDATE_SOURCE", None)
            or os.getenv("CANDIDATE_SOURCE", "mock")
        )
        source = get_candidate_source(source_name)
        raw_candidates = source.search(title=job.title, skills=job.skills, country=job.country)

        sanitizer = ProfileSanitizer()
        candidate_objs = []
        for person in raw_candidates:
            clean = sanitizer.sanitize(person, default_source=source_name)
            if not clean["name"] or not clean["profile_url"]:
                continue
            score = compute_match_percent(
                jd_skills=job.skills,
                candidate_skills=clean["skills"],
                jd_title=job.title,
                candidate_headline=clean["headline"],
            )
            candidate_objs.append(
                Candidate(
                    job=job,
                    name=clean["name"],
                    profile_url=clean["profile_url"],
                    headline=clean["headline"],
                    company=clean["company"],
                    location=clean["location"],
                    skills=clean["skills"],
                    summary=clean["summary"],
                    source=clean["source"],
                    match_percent=score,
                )
            )

        with transaction.atomic():
            Candidate.objects.filter(job=job).delete()
            Candidate.objects.bulk_create(candidate_objs)
            job.source_log = getattr(source, "last_source_log", {}) or {}
            job.status = Job.STATUS_DONE
            job.save(update_fields=["status", "source_log"])

    except Exception as exc:
        logger.exception("Error processing Job %s: %s", job_id, exc)
        job.status = Job.STATUS_FAILED
        job.error_message = str(exc)
        job.save(update_fields=["status", "error_message"])
