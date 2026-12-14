"""
Job-match scoring engine.

Combines:
- Required / preferred skill overlap (rule-based)
- Semantic similarity of full resume text vs job description (Sentence Transformers)
- Experience year range check
- Education keyword presence

Weights come from settings.JOB_MATCH_WEIGHTS.
"""

from typing import Dict, Any, Optional
from django.conf import settings

from .skill_extractor import SkillExtractor
from .semantic_matcher import SemanticMatcher
from .text_preprocessor import TextPreprocessor


class CandidateRanker:
    def __init__(self):
        self.skill_extractor = SkillExtractor()
        self.semantic = SemanticMatcher()
        self.preprocessor = TextPreprocessor()
        self.weights = getattr(settings, "JOB_MATCH_WEIGHTS", {
            "required_skills": 40,
            "semantic_similarity": 30,
            "experience": 20,
            "education": 10,
        })

    def rank(
        self,
        resume_text: str,
        job_description: str,
        required_skills: list,
        preferred_skills: list = None,
        min_exp: float = 0,
        max_exp: float = 50,
        required_education: str = "",
        candidate_skills: list = None,
        candidate_exp_years: float = None,
        candidate_education: str = "",
    ) -> Dict[str, Any]:
        preferred_skills = preferred_skills or []
        candidate_skills = candidate_skills or []

        # If no explicit skills list, extract from resume
        if not candidate_skills and resume_text:
            extracted = self.skill_extractor.extract(resume_text)
            candidate_skills = extracted.get("all_keywords", [])

        skill_match = self.skill_extractor.match_skills(
            candidate_skills, required_skills, preferred_skills
        )

        # Semantic
        sem_pct = 0.0
        if resume_text and job_description:
            sem_pct = self.semantic.similarity_percent(resume_text, job_description)

        # Experience
        exp_score = self._experience_score(candidate_exp_years, min_exp, max_exp)

        # Education
        edu_score = self._education_score(candidate_education or resume_text, required_education)

        w = self.weights
        overall = (
            (skill_match["required_score"] / 100) * w.get("required_skills", 40)
            + (sem_pct / 100) * w.get("semantic_similarity", 30)
            + (exp_score / 100) * w.get("experience", 20)
            + (edu_score / 100) * w.get("education", 10)
        )
        overall = round(min(100, max(0, overall)), 1)

        strengths = []
        areas = []

        if skill_match["required_score"] >= 70:
            strengths.append(f"Matches {len(skill_match['matched_required'])} required skills.")
        else:
            areas.append(f"Missing required skills: {', '.join(skill_match['missing_required'][:8]) or 'several'}.")

        if sem_pct >= 60:
            strengths.append(f"Strong semantic alignment with the job description ({sem_pct}%).")
        elif sem_pct < 40:
            areas.append("Resume content has limited thematic overlap with the job description.")

        if exp_score >= 80:
            strengths.append("Experience range aligns with the role requirements.")
        elif candidate_exp_years is not None:
            areas.append(f"Experience ({candidate_exp_years} yrs) may be outside the preferred range ({min_exp}-{max_exp} yrs).")

        if overall >= 80:
            label = "Strong Match"
        elif overall >= 60:
            label = "Moderate Match"
        else:
            label = "Low Match"

        summary = (
            f"Overall job match score is {overall}/100 ({label}). "
            f"Required skills coverage: {skill_match['required_score']}%. "
            f"Semantic similarity to job description: {sem_pct}%. "
        )
        if skill_match["missing_required"]:
            summary += f"Key gaps: {', '.join(skill_match['missing_required'][:5])}."

        return {
            "overall_match_score": overall,
            "match_label": label,
            "semantic_similarity": sem_pct,
            "required_skills_score": skill_match["required_score"],
            "preferred_skills_score": skill_match["preferred_score"],
            "experience_score": exp_score,
            "education_score": edu_score,
            "matched_skills": skill_match["matched_required"] + skill_match["matched_preferred"],
            "matched_required": skill_match["matched_required"],
            "missing_required": skill_match["missing_required"],
            "matched_preferred": skill_match["matched_preferred"],
            "missing_preferred": skill_match["missing_preferred"],
            "strengths": strengths,
            "areas_for_review": areas,
            "ai_summary": summary,
            "model_used": "sentence-transformers/all-MiniLM-L6-v2" if self.semantic.is_available() else "token-overlap-fallback",
        }

    def _experience_score(self, years: Optional[float], min_e: float, max_e: float) -> float:
        if years is None:
            return 50.0  # unknown — neutral
        if min_e <= years <= max_e:
            return 100.0
        # Soft penalty outside range
        if years < min_e:
            gap = min_e - years
            return max(20, 100 - gap * 15)
        gap = years - max_e
        return max(40, 100 - gap * 8)

    def _education_score(self, text: str, required: str) -> float:
        if not required or not required.strip():
            return 100.0
        if not text:
            return 40.0
        req_lower = required.lower()
        text_lower = text.lower()
        # Simple keyword presence
        tokens = [t.strip() for t in re_split(req_lower) if len(t.strip()) > 2]
        if not tokens:
            return 70.0
        hits = sum(1 for t in tokens if t in text_lower)
        return round(min(100, (hits / len(tokens)) * 100 + 20), 1)


def re_split(s):
    import re
    return re.split(r"[,;/\|]+", s)
