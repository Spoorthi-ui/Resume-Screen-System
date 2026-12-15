"""Resume <-> job-description matching (pure Python, no Django imports).

Two clearly separated modes:

* AI semantic matching  - uses a pre-trained sentence-transformers model
  (optional dependency) to compare the meaning of the resume and the job text.
* Keyword-based scoring - plain Python word overlap, used automatically when
  the AI library/model is unavailable. Results are labelled accordingly.

Skill matching itself (required / preferred skills) is always keyword-based;
the AI model only contributes the "overall semantic similarity" component.
"""
import math
import re
from collections import Counter

from . import extraction, skills as skill_lib

METHOD_AI = "ai_semantic"
METHOD_KEYWORD = "keyword"

WEIGHTS = {"required": 50, "preferred": 15, "similarity": 15, "education": 10, "experience": 10}

STOPWORDS = set("""a an the and or of to in on for with is are was were be been by as at from that this
it its we you your our their they he she i will can should must have has had not but if than then so such
into over about across per using use used work working experience years year strong good ability skills
skill knowledge required preferred role job candidate candidates responsibilities requirements""".split())

_MODEL = None
_MODEL_FAILED = False


# ------------------------------------------------------------------ similarity
def _tokens(text):
    return [t for t in re.findall(r"[a-z][a-z0-9+#.]{1,}", text.lower()) if t not in STOPWORDS]


def keyword_similarity(a, b):
    """Cosine similarity of word counts (0..1). Plain Python, not AI."""
    ca, cb = Counter(_tokens(a)), Counter(_tokens(b))
    if not ca or not cb:
        return 0.0
    dot = sum(ca[t] * cb[t] for t in ca.keys() & cb.keys())
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    return dot / (na * nb) if na and nb else 0.0


def _load_model(name):
    global _MODEL, _MODEL_FAILED
    if _MODEL is not None:
        return _MODEL
    if _MODEL_FAILED:
        return None
    try:
        from sentence_transformers import SentenceTransformer
        _MODEL = SentenceTransformer(name)
    except Exception:
        _MODEL_FAILED = True
        _MODEL = None
    return _MODEL


def semantic_similarity(a, b, model_name="all-MiniLM-L6-v2"):
    """Return cosine similarity 0..1 from a pre-trained model, or None if unavailable."""
    model = _load_model(model_name)
    if model is None:
        return None
    try:
        from sentence_transformers import util
        emb = model.encode([a[:4000], b[:4000]], convert_to_tensor=True)
        cos = float(util.cos_sim(emb[0], emb[1]))
        return max(0.0, min(1.0, cos))
    except Exception:
        return None


def ai_available(model_name="all-MiniLM-L6-v2"):
    return _load_model(model_name) is not None


# --------------------------------------------------------------------- helpers
def _unique(seq):
    seen, out = set(), []
    for s in seq:
        k = s.lower()
        if k not in seen:
            seen.add(k)
            out.append(s)
    return out


def resolve_job_skills(job_title, job_description, required, preferred):
    """Decide which skills count as required / preferred for this screening."""
    required = [skill_lib.normalize_skill(s) for s in (required or []) if s.strip()]
    preferred = [skill_lib.normalize_skill(s) for s in (preferred or []) if s.strip()]
    source = "recruiter-entered skills"
    if not required:
        required = skill_lib.find_skills(job_description or "")
        source = "skills detected in the job description"
    if not required:
        required, default_pref = skill_lib.role_defaults(job_title)
        if not preferred:
            preferred = default_pref
        source = f"default skills for the '{job_title}' role"
    elif not preferred and source != "recruiter-entered skills":
        preferred = []
    required = _unique(required)
    preferred = [s for s in _unique(preferred) if s.lower() not in {r.lower() for r in required}]
    return required, preferred, source


def _education_score(parsed, education_required):
    degrees = parsed.get("education", [])
    if not (education_required or "").strip():
        return None, "No education requirement specified."
    wanted = [label for pattern, label in extraction.DEGREE_PATTERNS
              if re.search(pattern, education_required, re.IGNORECASE)]
    if not degrees:
        return 0.0, "No degree could be detected in the resume."
    best = max(extraction.DEGREE_RANK.get(d, 0) for d in degrees)
    if not wanted:  # e.g. "Any graduate"
        return 1.0, f"Resume lists: {', '.join(degrees)}."
    need = min(extraction.DEGREE_RANK.get(w, 0) for w in wanted)
    if best >= need:
        return 1.0, f"Meets education requirement ({', '.join(degrees)})."
    return 0.5, f"Has {', '.join(degrees)}, below the requested {education_required.strip()}."


def _experience_score(parsed, min_years, job_description):
    needed = float(min_years or 0)
    if needed <= 0:
        m = re.search(r"(\d{1,2})\s*\+?\s*(?:years?|yrs?)", job_description or "", re.IGNORECASE)
        needed = float(m.group(1)) if m and float(m.group(1)) <= 30 else 0
    if needed <= 0:
        return None, "No minimum experience specified."
    have = parsed.get("experience_years")
    if have is None:
        return 0.0, f"Needs {needed:g}+ years; experience duration could not be determined from the resume."
    ratio = min(have / needed, 1.0)
    return ratio, f"Needs {needed:g}+ years; resume indicates about {have:g} year(s)."


def classify(score, match_threshold=70, partial_threshold=40):
    if score >= match_threshold:
        return "matching"
    if score >= partial_threshold:
        return "partial"
    return "not_matching"


# ------------------------------------------------------------------ main entry
def match_resume(resume_text, parsed, job_title, job_description, required_skills=None,
                 preferred_skills=None, min_years=0, education_required="",
                 match_threshold=70, partial_threshold=40, use_ai=True,
                 model_name="all-MiniLM-L6-v2"):
    required, preferred, skills_source = resolve_job_skills(
        job_title, job_description, required_skills, preferred_skills)

    req_hit = [s for s in required if skill_lib.has_skill(resume_text, s)]
    req_miss = [s for s in required if s not in req_hit]
    pref_hit = [s for s in preferred if skill_lib.has_skill(resume_text, s)]
    pref_miss = [s for s in preferred if s not in pref_hit]

    job_text = f"{job_title}\n{job_description or ''}\n" + ", ".join(required + preferred)

    similarity, method = None, METHOD_KEYWORD
    if use_ai:
        similarity = semantic_similarity(resume_text, job_text, model_name)
        if similarity is not None:
            method = METHOD_AI
            # cosine similarities of related texts are rarely above ~0.7; stretch to 0..1
            similarity = max(0.0, min(1.0, (similarity - 0.15) / 0.55))
    if similarity is None:
        similarity = min(1.0, keyword_similarity(resume_text, job_text) * 1.6)

    edu_ratio, edu_note = _education_score(parsed, education_required)
    exp_ratio, exp_note = _experience_score(parsed, min_years, job_description)

    components = [
        ("Required skills", "required", (len(req_hit) / len(required)) if required else None,
         f"{len(req_hit)} of {len(required)} required skills found"),
        ("Preferred skills", "preferred", (len(pref_hit) / len(preferred)) if preferred else None,
         f"{len(pref_hit)} of {len(preferred)} preferred skills found"),
        ("Overall text similarity", "similarity", similarity,
         "Semantic similarity from a pre-trained AI model" if method == METHOD_AI
         else "Word-overlap similarity (keyword-based, not AI)"),
        ("Education", "education", edu_ratio, edu_note),
        ("Experience", "experience", exp_ratio, exp_note),
    ]
    active = [(label, key, ratio, note) for label, key, ratio, note in components if ratio is not None]
    total_weight = sum(WEIGHTS[k] for _, k, _, _ in active) or 1
    score = round(sum(ratio * WEIGHTS[k] for _, k, ratio, _ in active) / total_weight * 100)
    score = max(0, min(100, score))

    breakdown = [{
        "label": label, "key": key, "weight": WEIGHTS[key],
        "percent": round(ratio * 100) if ratio is not None else None, "note": note,
    } for label, key, ratio, note in components]

    candidate_skills = parsed.get("skills", [])
    wanted_lower = {s.lower() for s in required + preferred}
    extra = [s for s in candidate_skills if s.lower() not in wanted_lower]

    improvements = []
    if req_miss:
        improvements.append("Missing required skills: " + ", ".join(req_miss) + ".")
    if pref_miss:
        improvements.append("Could strengthen the profile with: " + ", ".join(pref_miss) + ".")
    if exp_ratio is not None and exp_ratio < 1:
        improvements.append(exp_note)
    if edu_ratio is not None and edu_ratio < 1:
        improvements.append(edu_note)

    qualifications = []
    if parsed.get("highest_degree"):
        qualifications.append(f"Highest detected degree: {parsed['highest_degree']}")
    if parsed.get("experience_years") is not None:
        qualifications.append(f"Approx. {parsed['experience_years']:g} year(s) of experience indicated")
    if parsed.get("certifications"):
        qualifications.append(f"{len(parsed['certifications'])} certification line(s) listed")
    if parsed.get("projects"):
        qualifications.append("Project work listed")

    status = classify(score, match_threshold, partial_threshold)
    return {
        "score": score,
        "status": status,
        "method": method,
        "method_label": ("AI semantic matching (pre-trained model) + keyword skill checks"
                         if method == METHOD_AI else
                         "Keyword-based scoring only - the AI model was unavailable or disabled"),
        "skills_source": skills_source,
        "required_skills": required,
        "preferred_skills": preferred,
        "required_matched": req_hit,
        "required_missing": req_miss,
        "preferred_matched": pref_hit,
        "preferred_missing": pref_miss,
        "extra_skills": extra,
        "breakdown": breakdown,
        "qualifications": qualifications,
        "improvements": improvements,
        "thresholds": {"matching": match_threshold, "partial": partial_threshold},
    }
