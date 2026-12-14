from django.test import TestCase
from finder.services.profile_sanitizer import ProfileSanitizer


class ProfileSanitizerTests(TestCase):
    def setUp(self):
        self.sanitizer = ProfileSanitizer()

    def test_drops_extra_personal_fields(self):
        raw = {
            "name": "Ananya Verma",
            "profile_url": "https://example.com/ananya",
            "headline": "Backend Engineer",
            "company": "CloudScale",
            "location": "Bengaluru, India",
            "skills": ["Python", "Django"],
            "summary": "Public bio.",
            "source": "GitHub",
            "email": "ananya@example.com",
            "phone": "+91 98765 43210",
            "home_address": "123 Main St",
            "dob": "1995-01-01",
            "photo": "https://example.com/photo.jpg",
            "salary": "30 LPA",
            "marital_status": "Single",
        }
        cleaned = self.sanitizer.sanitize(raw)
        self.assertEqual(
            set(cleaned.keys()),
            {"name", "profile_url", "headline", "company", "location", "skills", "summary", "source"},
        )

    def test_truncates_summary_to_300_chars(self):
        long_summary = "A" * 450
        cleaned = self.sanitizer.sanitize({"name": "Test", "profile_url": "https://example.com/t", "summary": long_summary})
        self.assertEqual(len(cleaned["summary"]), 300)

    def test_strips_html_and_discards_emails_and_phones(self):
        raw = {
            "name": "<b>Rohan</b> Sharma",
            "profile_url": "https://example.com/rohan",
            "headline": "Engineer <script>alert(1)</script> contact rohan@secret.io",
            "company": "<i>TechCorp</i>",
            "location": "Pune, India",
            "skills": ["<b>Python</b>", "Django"],
            "summary": "<p>Reach me at rohan.sharma@gmail.com or +91 98765 43210 or (415) 555-0199 for roles.</p>",
            "source": "GitHub",
        }
        cleaned = self.sanitizer.sanitize(raw)
        self.assertEqual(cleaned["name"], "Rohan Sharma")
        self.assertNotIn("<", cleaned["headline"])
        self.assertNotIn("rohan@secret.io", cleaned["headline"])
        self.assertEqual(cleaned["company"], "TechCorp")
        self.assertEqual(cleaned["skills"], ["Python", "Django"])
        self.assertNotIn("<p>", cleaned["summary"])
        self.assertNotIn("rohan.sharma@gmail.com", cleaned["summary"])
        self.assertNotIn("98765", cleaned["summary"])
        self.assertNotIn("555-0199", cleaned["summary"])
