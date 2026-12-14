"""
Text preprocessing utilities for resume analysis.
Beginner-friendly explanation:
- We clean raw text extracted from PDFs/DOCX so that AI and rule-based
  systems can work with consistent, noise-free input.
- Steps include lowercasing, removing extra whitespace, stripping special
  characters that ATS systems struggle with, and normalizing line breaks.
"""

import re
import unicodedata


class TextPreprocessor:
    """Clean and normalize resume / job description text."""

    @staticmethod
    def clean(text: str) -> str:
        if not text:
            return ""
        # Normalize unicode
        text = unicodedata.normalize("NFKC", text)
        # Replace non-breaking spaces and weird whitespace
        text = text.replace("\xa0", " ").replace("\u200b", "")
        # Collapse multiple spaces / tabs
        text = re.sub(r"[ \t]+", " ", text)
        # Normalize newlines
        text = re.sub(r"\r\n|\r", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @staticmethod
    def normalize_for_matching(text: str) -> str:
        """Lowercase and remove most punctuation for keyword / skill matching."""
        if not text:
            return ""
        text = text.lower()
        text = re.sub(r"[^\w\s\+\#\.]", " ", text)  # keep + # . for C++, C#, etc.
        text = re.sub(r"\s+", " ", text)
        return text.strip()

    @staticmethod
    def extract_emails(text: str) -> list:
        pattern = r"[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}"
        return list(set(re.findall(pattern, text or "")))

    @staticmethod
    def extract_phones(text: str) -> list:
        # Common phone patterns (India + international-ish)
        patterns = [
            r"(?:\+?\d{1,3}[-.\s]?)?\(?\d{2,4}\)?[-.\s]?\d{3,4}[-.\s]?\d{3,4}",
            r"\b\d{10}\b",
            r"\b\d{3}[-.\s]\d{3}[-.\s]\d{4}\b",
        ]
        phones = []
        for p in patterns:
            phones.extend(re.findall(p, text or ""))
        # Filter short / invalid
        cleaned = []
        for ph in phones:
            digits = re.sub(r"\D", "", ph)
            if 10 <= len(digits) <= 15:
                cleaned.append(ph.strip())
        return list(set(cleaned))

    @staticmethod
    def extract_name_heuristic(text: str, emails: list = None) -> str:
        """
        Simple heuristic: first non-empty line that looks like a name
        (2-4 words, mostly letters, not an email/phone/header).
        """
        if not text:
            return ""
        lines = [l.strip() for l in text.split("\n") if l.strip()]
        skip_keywords = {
            "resume", "curriculum", "vitae", "cv", "profile", "objective",
            "summary", "experience", "education", "skills", "contact",
            "phone", "email", "address", "linkedin", "github"
        }
        for line in lines[:12]:
            lower = line.lower()
            if any(k in lower for k in skip_keywords):
                continue
            if emails and any(e.lower() in lower for e in emails):
                continue
            if re.search(r"\d{5,}", line):  # likely phone
                continue
            words = line.split()
            if 1 <= len(words) <= 5 and all(re.match(r"^[A-Za-z\.\-']+$", w) for w in words):
                # Title-case names look good
                if line[0].isupper() or line.isupper():
                    return line.title() if line.isupper() else line
        return ""
