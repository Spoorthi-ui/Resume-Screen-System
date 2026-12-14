"""
ATS Compatibility Checker.

Beginner explanation:
This module does NOT use a neural network for the ATS score.
Instead it applies transparent, rule-based checks that mirror what many
real ATS parsers look for:

1. Contact information presence (email, phone, name)
2. Standard section headings (Experience, Education, Skills, Summary...)
3. Formatting signals that break parsers (tables, very low text extraction)
4. Keyword density / skill presentation
5. Overall readability of extracted text

Each category produces a sub-score. Weighted sum = overall ATS score (0-100).
Weights are configurable in Django settings (ATS_SCORE_WEIGHTS).
"""

import re
from typing import Dict, Any, List, Tuple
from django.conf import settings

from .text_preprocessor import TextPreprocessor
from .skill_extractor import SkillExtractor
from .resume_parser import ResumeParser


SECTION_PATTERNS = {
    "summary": [
        r"\b(professional\s+)?summary\b", r"\bobjective\b", r"\bprofile\b",
        r"\babout\s+me\b", r"\bcareer\s+summary\b",
    ],
    "skills": [
        r"\bskills\b", r"\btechnical\s+skills\b", r"\bcore\s+competencies\b",
        r"\btechnologies\b", r"\bexpertise\b",
    ],
    "experience": [
        r"\b(work\s+)?experience\b", r"\bemployment\b", r"\bwork\s+history\b",
        r"\bprofessional\s+experience\b", r"\bcareer\s+history\b",
    ],
    "education": [
        r"\beducation\b", r"\bacademic\b", r"\bqualifications\b",
        r"\bdegrees?\b",
    ],
    "certifications": [
        r"\bcertifications?\b", r"\blicenses?\b", r"\bcredentials\b",
    ],
    "projects": [
        r"\bprojects?\b", r"\bpersonal\s+projects?\b", r"\bkey\s+projects?\b",
    ],
    "achievements": [
        r"\bachievements?\b", r"\bawards?\b", r"\baccomplishments?\b",
    ],
}


class ATSChecker:
    def __init__(self):
        self.preprocessor = TextPreprocessor()
        self.skill_extractor = SkillExtractor()
        self.parser = ResumeParser()
        self.weights = getattr(settings, "ATS_SCORE_WEIGHTS", {
            "structure_formatting": 25,
            "sections": 25,
            "readability": 20,
            "contact": 10,
            "keyword_content": 20,
        })

    def analyze_file(self, file_path: str) -> Dict[str, Any]:
        """Full pipeline: parse file → analyze text → return scores + details."""
        parsed = self.parser.parse(file_path)
        text = parsed.get("text", "")
        signals = parsed.get("formatting_signals", {})
        quality = parsed.get("extraction_quality", "failed")

        analysis = self.analyze_text(text, formatting_signals=signals, extraction_quality=quality)
        analysis["parsed"] = {
            "page_count": parsed.get("page_count", 0),
            "extraction_quality": quality,
            "error": parsed.get("error"),
        }
        return analysis

    def analyze_text(
        self,
        text: str,
        formatting_signals: Dict = None,
        extraction_quality: str = "good",
    ) -> Dict[str, Any]:
        formatting_signals = formatting_signals or {}
        text = text or ""

        # --- Contact ---
        emails = self.preprocessor.extract_emails(text)
        phones = self.preprocessor.extract_phones(text)
        name = self.preprocessor.extract_name_heuristic(text, emails)
        contact_score, contact_details = self._score_contact(name, emails, phones)

        # --- Sections ---
        detected, missing, section_score = self._score_sections(text)

        # --- Formatting / structure ---
        fmt_score, fmt_issues = self._score_formatting(text, formatting_signals, extraction_quality)

        # --- Readability ---
        read_score, read_notes = self._score_readability(text, extraction_quality)

        # --- Keywords / content quality ---
        skills_data = self.skill_extractor.extract(text)
        kw_score, kw_details = self._score_keywords(text, skills_data)

        # Weighted overall
        w = self.weights
        overall = (
            (fmt_score / 100) * w.get("structure_formatting", 25)
            + (section_score / 100) * w.get("sections", 25)
            + (read_score / 100) * w.get("readability", 20)
            + (contact_score / 100) * w.get("contact", 10)
            + (kw_score / 100) * w.get("keyword_content", 20)
        )
        overall = round(min(100, max(0, overall)), 1)

        strengths = []
        improvements = []
        recommendations = []

        if contact_score >= 80:
            strengths.append("Contact information is present and extractable.")
        else:
            improvements.append("Contact information is incomplete or hard to parse.")
            recommendations.append("Place your full name, professional email, and phone number at the top of the resume in plain text.")

        if section_score >= 80:
            strengths.append("Standard resume sections are clearly present.")
        else:
            improvements.append(f"Missing or unclear sections: {', '.join(missing) if missing else 'several key sections'}.")
            recommendations.append("Use clear headings such as Summary, Skills, Experience, Education, Projects, and Certifications.")

        if fmt_score >= 80:
            strengths.append("Document formatting appears ATS-friendly.")
        else:
            improvements.extend(fmt_issues[:3])
            recommendations.append("Prefer a single-column layout, avoid tables and text boxes, and use standard fonts.")

        if extraction_quality == "poor":
            improvements.append("Text extraction quality is low — the file may be scanned or image-based.")
            recommendations.append("Export or save the resume as a text-based PDF or DOCX, not a scanned image.")

        if kw_score >= 70:
            strengths.append("Relevant technical keywords and skills are present.")
        else:
            improvements.append("Limited detectable skills/keywords.")
            recommendations.append("List relevant technical skills explicitly under a Skills section.")

        if overall >= 80:
            label = "Strong ATS Compatibility"
        elif overall >= 60:
            label = "Moderate ATS Compatibility"
        else:
            label = "Needs Improvement"

        return {
            "overall_score": overall,
            "score_label": label,
            "structure_score": round(fmt_score, 1),
            "formatting_score": round(fmt_score, 1),
            "section_score": round(section_score, 1),
            "readability_score": round(read_score, 1),
            "contact_score": round(contact_score, 1),
            "keyword_score": round(kw_score, 1),
            "extracted_name": name or "Not Available",
            "extracted_email": emails[0] if emails else "Not Available",
            "extracted_phone": phones[0] if phones else "Not Available",
            "emails": emails,
            "phones": phones,
            "detected_sections": detected,
            "missing_sections": missing,
            "formatting_issues": fmt_issues,
            "readability_notes": read_notes,
            "skills": skills_data,
            "keywords_found": skills_data.get("all_keywords", []),
            "strengths": strengths,
            "improvements": improvements,
            "recommendations": recommendations,
            "disclaimer": (
                "This ATS score is an estimated compatibility assessment based on "
                "common parsing rules. Different Applicant Tracking Systems use "
                "different engines; a high score does not guarantee identical ranking "
                "on every platform."
            ),
        }

    def _score_contact(self, name, emails, phones) -> Tuple[float, Dict]:
        score = 0
        if name and name != "Not Available":
            score += 40
        if emails:
            score += 35
        if phones:
            score += 25
        return float(score), {"name": name, "emails": emails, "phones": phones}

    def _score_sections(self, text: str) -> Tuple[List, List, float]:
        lower = text.lower()
        detected = []
        missing = []
        # Core sections weight more
        core = ["summary", "skills", "experience", "education"]
        optional = ["certifications", "projects", "achievements"]
        points = 0
        max_points = 0

        for section, patterns in SECTION_PATTERNS.items():
            max_points += 15 if section in core else 8
            found = any(re.search(p, lower) for p in patterns)
            if found:
                detected.append(section)
                points += 15 if section in core else 8
            else:
                if section in core:
                    missing.append(section)

        score = (points / max_points * 100) if max_points else 0
        return detected, missing, score

    def _score_formatting(self, text, signals, quality) -> Tuple[float, List[str]]:
        score = 100.0
        issues = []

        if quality == "failed":
            return 10.0, ["Could not extract text from the document."]
        if quality == "poor":
            score -= 40
            issues.append("Low text extraction quality (possible scanned/image PDF).")

        if signals.get("has_tables"):
            score -= 15
            issues.append("Tables detected — many ATS parsers struggle with table layouts.")

        if signals.get("possible_scanned"):
            score -= 25
            issues.append("Document may be image-based / scanned.")

        # Unusual characters
        weird = len(re.findall(r"[^\x00-\x7F\u00A0-\u024F]", text))
        if weird > 20:
            score -= 10
            issues.append("Unusual Unicode symbols detected.")

        # Very short document
        if len(text) < 200:
            score -= 20
            issues.append("Resume text is very short; content may be missing.")

        return max(0, score), issues

    def _score_readability(self, text, quality) -> Tuple[float, List[str]]:
        notes = []
        if quality == "failed":
            return 5.0, ["Text could not be read."]
        if quality == "poor":
            notes.append("Parsing quality is poor.")
            return 35.0, notes

        score = 80.0
        lines = [l for l in text.split("\n") if l.strip()]
        if len(lines) < 10:
            score -= 15
            notes.append("Few content lines detected.")
        avg_line = sum(len(l) for l in lines) / len(lines) if lines else 0
        if avg_line > 120:
            score -= 10
            notes.append("Very long lines — possible multi-column or missing line breaks.")
        if len(text) > 500:
            score += 10
        return min(100, max(0, score)), notes

    def _score_keywords(self, text, skills_data) -> Tuple[float, Dict]:
        tech = skills_data.get("technical_skills", [])
        soft = skills_data.get("soft_skills", [])
        total = len(tech) + len(soft)
        # Reward having a reasonable number of identifiable skills
        if total >= 12:
            score = 95
        elif total >= 8:
            score = 80
        elif total >= 5:
            score = 65
        elif total >= 2:
            score = 45
        else:
            score = 20
        return float(score), {"tech_count": len(tech), "soft_count": len(soft)}
