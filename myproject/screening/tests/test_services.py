"""Tests for extraction, ATS scoring and matching (no database needed)."""
from django.test import SimpleTestCase

from screening.services import ats, extraction as ex, matching, skills

from .helpers import RESUME_TEXT, make_docx_bytes, make_pdf_bytes


class ExtractionTests(SimpleTestCase):
    def test_docx_extraction_and_fields(self):
        text = ex.extract_text("a.docx", make_docx_bytes())
        p = ex.parse_resume(text)
        self.assertEqual(p["name"], "Priya Sharma")
        self.assertEqual(p["email"], "priya.sharma@example.com")
        self.assertIn("98765", p["phone"])
        self.assertIn("Django", p["skills"])
        self.assertIn("B.Tech / B.E", p["education"])
        self.assertTrue(p["certifications"])
        self.assertTrue(p["projects"])

    def test_pdf_extraction(self):
        text = ex.extract_text("a.pdf", make_pdf_bytes())
        self.assertIn("priya.sharma@example.com", text)

    def test_missing_fields_are_empty_not_invented(self):
        p = ex.parse_resume("Skills\nPython only here, nothing else of use in this tiny document.")
        self.assertEqual(p["name"], "")
        self.assertEqual(p["email"], "")
        self.assertEqual(p["phone"], "")
        self.assertIsNone(p["experience_years"])
        self.assertEqual(p["education"], [])

    def test_rejects_bad_files(self):
        for name, data in [("a.txt", b"x"), ("a.pdf", b"not a pdf"), ("a.docx", b"PKxx"), ("a.pdf", b"")]:
            with self.assertRaises(ex.ResumeError):
                ex.validate_file(name, data)

    def test_rejects_oversized_file(self):
        with self.assertRaises(ex.ResumeError):
            ex.validate_file("a.pdf", b"%PDF" + b"0" * (6 * 1024 * 1024), max_mb=5)

    def test_corrupt_docx_is_handled(self):
        with self.assertRaises(ex.ResumeError):
            ex.extract_text("a.docx", b"PK\x03\x04 broken")


class SkillTests(SimpleTestCase):
    def test_common_words_are_not_skills(self):
        self.assertEqual(skills.find_skills("go ahead, express yourself, spring is here"), [])

    def test_aliases(self):
        self.assertIn("React", skills.find_skills("Built UIs with ReactJS"))
        self.assertIn("PostgreSQL", skills.find_skills("Used postgres daily"))


class AtsTests(SimpleTestCase):
    def test_good_resume_scores_high_with_disclaimer(self):
        p = ex.parse_resume(RESUME_TEXT)
        r = ats.check_ats(RESUME_TEXT, p)
        self.assertGreaterEqual(r["score"], 80)
        self.assertLessEqual(r["score"], 100)
        self.assertIn("estimate", r["disclaimer"])
        self.assertEqual(r["missing_sections"], [])

    def test_poor_resume_reports_missing_sections(self):
        text = "Some person\nI like computers and I am looking for a job in the field of computing today."
        r = ats.check_ats(text, ex.parse_resume(text))
        self.assertLess(r["score"], 40)
        self.assertIn("Education", r["missing_sections"])
        self.assertIn("Work Experience", r["missing_sections"])
        self.assertTrue(r["suggestions"])


class MatchingTests(SimpleTestCase):
    def setUp(self):
        self.parsed = ex.parse_resume(RESUME_TEXT)

    def test_matching_candidate(self):
        m = matching.match_resume(RESUME_TEXT, self.parsed, "Django Developer",
                                  "Django developer with Python and REST API.", use_ai=False)
        self.assertEqual(m["status"], "matching")
        self.assertEqual(m["method"], "keyword")
        self.assertEqual(m["required_missing"], [])

    def test_non_matching_candidate_lists_missing_skills(self):
        m = matching.match_resume(RESUME_TEXT, self.parsed, "Java Developer", "", use_ai=False)
        self.assertEqual(m["status"], "not_matching")
        self.assertIn("Java", m["required_missing"])

    def test_configurable_thresholds(self):
        args = (RESUME_TEXT, self.parsed, "Django Developer", "Django, Python, Kubernetes, AWS, Java")
        lenient = matching.match_resume(*args, match_threshold=10, partial_threshold=5, use_ai=False)
        strict = matching.match_resume(*args, match_threshold=99, partial_threshold=98, use_ai=False)
        self.assertEqual(lenient["status"], "matching")
        self.assertEqual(strict["status"], "not_matching")

    def test_explicit_skills_and_experience_requirement(self):
        m = matching.match_resume(RESUME_TEXT, self.parsed, "Django Developer", "x",
                                  required_skills=["Python", "Kubernetes"], min_years=10, use_ai=False)
        self.assertIn("Kubernetes", m["required_missing"])
        self.assertTrue(any("year" in i.lower() for i in m["improvements"]))

    def test_falls_back_when_ai_unavailable(self):
        m = matching.match_resume(RESUME_TEXT, self.parsed, "Python Developer", "", use_ai=True,
                                  model_name="definitely-not-a-real-model")
        self.assertEqual(m["method"], "keyword")
        self.assertIn("Keyword-based", m["method_label"])
