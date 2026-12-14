from django.test import TestCase
from finder.services.scoring import compute_match_percent, normalize_skill


class ScoringTests(TestCase):
    def test_normalize_skill_synonyms(self):
        self.assertEqual(normalize_skill("JS"), "javascript")
        self.assertEqual(normalize_skill("NodeJS"), "node.js")
        self.assertEqual(normalize_skill("k8s"), "kubernetes")
        self.assertEqual(normalize_skill("Postgres"), "postgresql")

    def test_exact_and_synonym_match_with_title_bonus(self):
        score = compute_match_percent(
            jd_skills=["Python", "JavaScript", "PostgreSQL"],
            candidate_skills=["py", "js", "postgres"],
            jd_title="Backend Engineer",
            candidate_headline="Senior Backend Engineer at Acme",
        )
        self.assertEqual(score, 100.0)

    def test_partial_overlap_and_case_insensitivity(self):
        score = compute_match_percent(
            jd_skills=["Python", "Django", "Docker", "Kubernetes"],
            candidate_skills=["python", "DOCKER"],
            jd_title="Platform Engineer",
            candidate_headline="Developer",
        )
        # 2 of 4 weighted skills matched, no title overlap -> should be between 30 and 60
        self.assertGreater(score, 30.0)
        self.assertLess(score, 60.0)
        self.assertEqual(score, round(score, 1))

    def test_empty_jd_skills_returns_zero_or_title_bonus(self):
        score_no_title = compute_match_percent(
            jd_skills=[],
            candidate_skills=["Python"],
        )
        self.assertEqual(score_no_title, 0.0)
