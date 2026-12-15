"""Resume text extraction and field parsing (pure Python, no Django imports).

Only information actually present in the resume is returned. Anything that
cannot be found is left empty / None - nothing is guessed or invented.
"""
import io
import re
import zipfile
from datetime import date

from . import skills as skill_lib


class ResumeError(Exception):
    """Raised for invalid, unreadable or unsupported resume files."""


# ------------------------------------------------------------------ validation
def validate_file(filename, data, allowed=(".pdf", ".docx"), max_mb=5):
    """Check extension, size and file signature. Returns the extension."""
    name = (filename or "").lower()
    ext = "." + name.rsplit(".", 1)[-1] if "." in name else ""
    if ext not in allowed:
        raise ResumeError("Unsupported file type. Please upload a PDF or DOCX resume.")
    if not data:
        raise ResumeError("The uploaded file is empty.")
    if len(data) > max_mb * 1024 * 1024:
        raise ResumeError(f"File is too large. Maximum allowed size is {max_mb} MB.")
    if ext == ".pdf" and not data[:5].startswith(b"%PDF"):
        raise ResumeError("This file is not a valid PDF document.")
    if ext == ".docx" and not (data[:2] == b"PK" and zipfile.is_zipfile(io.BytesIO(data))):
        raise ResumeError("This file is not a valid DOCX document.")
    return ext


# ------------------------------------------------------------- text extraction
def extract_pdf_text(data):
    try:
        from pypdf import PdfReader
    except ImportError as exc:  # pragma: no cover
        raise ResumeError("PDF support requires the 'pypdf' package.") from exc
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception:
                raise ResumeError("This PDF is password protected and cannot be read.")
        pages = [(page.extract_text() or "") for page in reader.pages]
    except ResumeError:
        raise
    except Exception as exc:
        raise ResumeError("The PDF could not be read. It may be corrupted.") from exc
    return "\n".join(pages)


def extract_docx_text(data):
    try:
        import docx
    except ImportError as exc:  # pragma: no cover
        raise ResumeError("DOCX support requires the 'python-docx' package.") from exc
    try:
        document = docx.Document(io.BytesIO(data))
    except Exception as exc:
        raise ResumeError("The DOCX file could not be read. It may be corrupted.") from exc
    lines = [p.text for p in document.paragraphs]
    for table in document.tables:  # many resumes put content in tables
        for row in table.rows:
            cells = []
            for cell in row.cells:
                t = cell.text.strip()
                if t and t not in cells:
                    cells.append(t)
            if cells:
                lines.append(" | ".join(cells))
    return "\n".join(lines)


def clean_text(text):
    text = (text or "").replace("\x00", " ").replace("\r", "\n").replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def extract_text(filename, data, **validate_kwargs):
    """Validate the file, extract and clean its text. Raises ResumeError."""
    ext = validate_file(filename, data, **validate_kwargs)
    raw = extract_pdf_text(data) if ext == ".pdf" else extract_docx_text(data)
    text = clean_text(raw)
    if len(text) < 40:
        raise ResumeError(
            "Very little text could be read from this file. It may be a scanned image "
            "or an image-only PDF - please upload a text-based resume."
        )
    return text


# --------------------------------------------------------------- field parsing
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?<![\d])(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3,5}\)?[\s.-]?)?\d{3,5}[\s.-]?\d{3,5}(?![\d])")

SECTION_HEADINGS = {
    "summary": ["summary", "professional summary", "career summary", "profile", "objective",
                "career objective", "about me", "about"],
    "skills": ["skills", "technical skills", "key skills", "core competencies", "skills & tools",
               "technical proficiency", "skills and tools"],
    "education": ["education", "academic background", "educational qualifications",
                  "academic qualifications", "education & qualifications", "qualifications"],
    "experience": ["experience", "work experience", "professional experience", "employment history",
                   "work history", "internship", "internships", "internship experience", "career history"],
    "projects": ["projects", "academic projects", "personal projects", "key projects", "project work"],
    "certifications": ["certifications", "certificates", "certification", "licenses & certifications",
                       "courses", "training", "achievements & certifications"],
}
_HEADING_LOOKUP = {h: key for key, hs in SECTION_HEADINGS.items() for h in hs}

DEGREE_PATTERNS = [
    (r"\bph\.?\s?d\b|\bdoctorate\b", "PhD"),
    (r"\bm\.?\s?tech\b|\bmaster of technology\b", "M.Tech"),
    (r"\bm\.?\s?c\.?\s?a\b|\bmaster of computer applications?\b", "MCA"),
    (r"\bm\.?\s?b\.?\s?a\b|\bmaster of business administration\b", "MBA"),
    (r"\bm\.?\s?sc\b|\bmaster of science\b", "M.Sc"),
    (r"\bb\.?\s?tech\b|\bb\.?\s?e\b\.?(?=\s|,|$)|\bbachelor of (technology|engineering)\b", "B.Tech / B.E"),
    (r"\bb\.?\s?c\.?\s?a\b|\bbachelor of computer applications?\b", "BCA"),
    (r"\bb\.?\s?sc\b|\bbachelor of science\b", "B.Sc"),
    (r"\bb\.?\s?com\b|\bbachelor of commerce\b", "B.Com"),
    (r"\bb\.?\s?b\.?\s?a\b|\bbachelor of business administration\b", "BBA"),
    (r"\bdiploma\b", "Diploma"),
]
DEGREE_RANK = {"Diploma": 1, "B.Sc": 2, "B.Com": 2, "BBA": 2, "BCA": 2, "B.Tech / B.E": 3,
               "MBA": 4, "M.Sc": 4, "MCA": 4, "M.Tech": 4, "PhD": 5}


def _heading_key(line):
    cleaned = re.sub(r"[^a-z& ]", "", line.lower()).strip()
    if not cleaned or len(cleaned) > 40:
        return None
    return _HEADING_LOOKUP.get(cleaned)


def split_sections(text):
    """Split resume text into {section_key: text} using heading lines."""
    sections, current = {}, None
    for line in text.split("\n"):
        stripped = line.strip().rstrip(":")
        key = _heading_key(stripped)
        if key:
            current = key
            sections.setdefault(current, [])
            continue
        if current and stripped:
            sections[current].append(stripped)
    return {k: "\n".join(v) for k, v in sections.items()}


def extract_email(text):
    m = EMAIL_RE.search(text)
    return m.group(0).lower() if m else ""


def extract_phone(text):
    for m in PHONE_RE.finditer(text):
        candidate = m.group(0).strip()
        digits = re.sub(r"\D", "", candidate)
        if 10 <= len(digits) <= 13 and not re.fullmatch(r"(19|20)\d{2}\D*(19|20)\d{2}", candidate):
            return candidate
    return ""


def extract_name(text, email=""):
    """Heuristic: the first short, alphabetic, non-heading line near the top."""
    for line in text.split("\n")[:8]:
        line = line.strip()
        if not line or "@" in line or any(ch.isdigit() for ch in line):
            continue
        if _heading_key(line.rstrip(":")) or line.lower() in {"resume", "curriculum vitae", "cv"}:
            continue
        words = line.replace("|", " ").split()
        if 2 <= len(words) <= 4 and all(re.fullmatch(r"[A-Za-z.'-]+", w) for w in words):
            return " ".join(w.capitalize() if w.isupper() else w for w in words)
    return ""


def extract_education(sections, text):
    source = sections.get("education") or text
    found = []
    for pattern, label in DEGREE_PATTERNS:
        if re.search(pattern, source, re.IGNORECASE) and label not in found:
            found.append(label)
    lines = [ln for ln in sections.get("education", "").split("\n") if ln][:6]
    return {"degrees": found, "details": lines}


def highest_degree(degrees):
    return max(degrees, key=lambda d: DEGREE_RANK.get(d, 0)) if degrees else ""


def estimate_experience_years(text, sections=None):
    """Years of experience from explicit claims ("3 years") or dated ranges.

    Returns a float or None when nothing reliable is found.
    """
    claims = [float(m.group(1)) for m in
              re.finditer(r"(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)\b", text, re.IGNORECASE)]
    claims = [c for c in claims if c <= 40]
    source = (sections or {}).get("experience", "")
    total = 0.0
    this_year = date.today().year
    for m in re.finditer(
        r"(?:[A-Za-z]{3,9}\.?\s+)?((?:19|20)\d{2})\s*(?:-|–|—|to)\s*"
        r"(?:[A-Za-z]{3,9}\.?\s+)?((?:19|20)\d{2}|present|current|now|till date)",
        source, re.IGNORECASE,
    ):
        start = int(m.group(1))
        end_raw = m.group(2).lower()
        end = this_year if not end_raw.isdigit() else int(end_raw)
        if 0 <= end - start <= 40:
            total += max(end - start, 0)
    candidates = []
    if claims:
        candidates.append(max(claims))
    if total:
        candidates.append(total)
    return max(candidates) if candidates else None


def parse_resume(text):
    """Return a dict of everything we could genuinely read from the resume text."""
    sections = split_sections(text)
    email = extract_email(text)
    education = extract_education(sections, text)

    def lines_of(key, limit=12):
        return [ln for ln in sections.get(key, "").split("\n") if ln][:limit]

    return {
        "name": extract_name(text, email),
        "email": email,
        "phone": extract_phone(text),
        "skills": skill_lib.find_skills(text),
        "education": education["degrees"],
        "education_details": education["details"],
        "highest_degree": highest_degree(education["degrees"]),
        "experience_years": estimate_experience_years(text, sections),
        "experience_lines": lines_of("experience"),
        "projects": lines_of("projects"),
        "certifications": lines_of("certifications"),
        "summary": " ".join(lines_of("summary", 4)),
        "sections_found": sorted(sections.keys()),
        "word_count": len(text.split()),
    }
