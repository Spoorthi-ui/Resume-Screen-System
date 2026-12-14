"""
Skill and keyword extraction from resume text.

Beginner explanation:
- We maintain a curated list of common technical and soft skills.
- We also look for section headers (Skills, Technical Skills, etc.) and
  extract items listed near them.
- Matching is case-insensitive and handles simple variants (Python vs python).
- This is rule-based + dictionary lookup — not a trained ML classifier —
  which keeps it transparent and easy to extend.
"""

import re
from typing import List, Dict, Set
from .text_preprocessor import TextPreprocessor


# Curated skill vocabulary (extendable)
TECHNICAL_SKILLS = {
    # Programming languages
    "python", "java", "javascript", "typescript", "c++", "c#", "c", "go", "golang",
    "rust", "kotlin", "swift", "php", "ruby", "scala", "r", "matlab", "perl",
    "html", "css", "sql", "bash", "shell", "powershell",
    # Frameworks & libraries
    "django", "flask", "fastapi", "spring", "spring boot", "react", "angular",
    "vue", "vue.js", "node.js", "nodejs", "express", "next.js", "nuxt",
    "laravel", "rails", "asp.net", ".net", "jquery", "bootstrap", "tailwind",
    "tensorflow", "pytorch", "keras", "scikit-learn", "pandas", "numpy",
    "opencv", "huggingface", "transformers", "spacy", "nltk",
    # Databases
    "mysql", "postgresql", "postgres", "mongodb", "redis", "sqlite", "oracle",
    "sql server", "dynamodb", "cassandra", "elasticsearch", "neo4j",
    # Cloud & DevOps
    "aws", "azure", "gcp", "google cloud", "docker", "kubernetes", "k8s",
    "jenkins", "gitlab ci", "github actions", "terraform", "ansible",
    "ci/cd", "linux", "nginx", "apache",
    # Tools & other
    "git", "github", "jira", "confluence", "figma", "postman", "swagger",
    "rest api", "graphql", "microservices", "agile", "scrum", "kanban",
    "machine learning", "deep learning", "nlp", "computer vision", "data science",
    "etl", "data analysis", "power bi", "tableau", "excel", "spark", "hadoop",
    "kafka", "rabbitmq", "celery", "redis", "selenium", "cypress", "pytest",
    "junit", "unittest", "oop", "design patterns", "system design",
    "blockchain", "solidity", "web3", "ios", "android", "react native", "flutter",
}

SOFT_SKILLS = {
    "communication", "leadership", "teamwork", "problem solving", "problem-solving",
    "critical thinking", "time management", "adaptability", "creativity",
    "collaboration", "presentation", "negotiation", "mentoring", "analytical",
    "organizational", "interpersonal", "conflict resolution", "decision making",
}


class SkillExtractor:
    def __init__(self):
        self.preprocessor = TextPreprocessor()
        self.tech_skills = TECHNICAL_SKILLS
        self.soft_skills = SOFT_SKILLS

    def extract(self, text: str) -> Dict[str, List[str]]:
        """Return technical_skills, soft_skills, and all_keywords found."""
        if not text:
            return {"technical_skills": [], "soft_skills": [], "all_keywords": []}

        normalized = self.preprocessor.normalize_for_matching(text)
        found_tech = set()
        found_soft = set()

        # Multi-word skills first (longer matches preferred)
        sorted_tech = sorted(self.tech_skills, key=len, reverse=True)
        sorted_soft = sorted(self.soft_skills, key=len, reverse=True)

        for skill in sorted_tech:
            pattern = r"\b" + re.escape(skill) + r"\b"
            if re.search(pattern, normalized):
                found_tech.add(skill)

        for skill in sorted_soft:
            pattern = r"\b" + re.escape(skill) + r"\b"
            if re.search(pattern, normalized):
                found_soft.add(skill)

        # Also parse explicit Skills section for extra tokens
        section_skills = self._extract_from_skills_section(text)
        for s in section_skills:
            s_norm = s.lower().strip()
            if s_norm in self.tech_skills or any(s_norm in t for t in self.tech_skills):
                found_tech.add(s_norm)
            elif s_norm in self.soft_skills:
                found_soft.add(s_norm)
            else:
                # Unknown but listed under skills — keep as technical-ish
                if len(s_norm) > 1:
                    found_tech.add(s_norm)

        tech_list = sorted(found_tech)
        soft_list = sorted(found_soft)
        return {
            "technical_skills": tech_list,
            "soft_skills": soft_list,
            "all_keywords": tech_list + soft_list,
        }

    def _extract_from_skills_section(self, text: str) -> List[str]:
        """Pull bullet/comma items under a Skills heading."""
        patterns = [
            r"(?:technical\s+)?skills?\s*[:\-]?\s*\n(.*?)(?:\n\s*\n|\n(?:experience|education|projects|certifications|work history|employment))",
            r"(?:technical\s+)?skills?\s*[:\-]?\s*(.+?)(?:\n\s*\n|$)",
        ]
        items = []
        lower = text.lower()
        for pat in patterns:
            m = re.search(pat, text, re.IGNORECASE | re.DOTALL)
            if m:
                block = m.group(1)
                # Split on commas, pipes, bullets, newlines
                parts = re.split(r"[,|•·\n\r]+", block)
                for p in parts:
                    p = re.sub(r"^[\-\*\d\.\)]+\s*", "", p).strip()
                    if 1 < len(p) < 40:
                        items.append(p)
                break
        return items

    def match_skills(self, resume_skills: List[str], required: List[str], preferred: List[str] = None) -> Dict:
        """Compare resume skills against job required/preferred lists."""
        preferred = preferred or []
        resume_set = {s.lower().strip() for s in resume_skills}
        req_set = {s.lower().strip() for s in required if s.strip()}
        pref_set = {s.lower().strip() for s in preferred if s.strip()}

        matched_req = sorted(resume_set & req_set)
        missing_req = sorted(req_set - resume_set)
        matched_pref = sorted(resume_set & pref_set)
        missing_pref = sorted(pref_set - resume_set)

        req_score = (len(matched_req) / len(req_set) * 100) if req_set else 100.0
        pref_score = (len(matched_pref) / len(pref_set) * 100) if pref_set else 100.0

        return {
            "matched_required": matched_req,
            "missing_required": missing_req,
            "matched_preferred": matched_pref,
            "missing_preferred": missing_pref,
            "required_score": round(req_score, 1),
            "preferred_score": round(pref_score, 1),
        }
