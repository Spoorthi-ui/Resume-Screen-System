"""Glue between uploaded files, the analysis services and the database."""
import os

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction

from ..models import Candidate, Screening
from . import ats, extraction, matching


def analyze_text(text, job_title, job_description, job=None):
    """Run parsing + ATS + matching on resume text. Returns (parsed, ats_result, match_result)."""
    parsed = extraction.parse_resume(text)
    ats_result = ats.check_ats(text, parsed)
    match_result = matching.match_resume(
        text, parsed, job_title, job_description,
        required_skills=job.required_list if job else None,
        preferred_skills=job.preferred_list if job else None,
        min_years=job.min_experience_years if job else 0,
        education_required=job.education_required if job else "",
        match_threshold=settings.MATCH_THRESHOLD,
        partial_threshold=settings.PARTIAL_THRESHOLD,
        use_ai=settings.ENABLE_SEMANTIC_AI,
        model_name=settings.SEMANTIC_MODEL_NAME,
    )
    return parsed, ats_result, match_result


def get_or_create_candidate(owner, parsed):
    email = parsed.get("email", "")
    candidate = None
    if email:
        candidate = Candidate.objects.filter(owner=owner, email__iexact=email).first()
    if candidate:
        changed = False
        if not candidate.name and parsed.get("name"):
            candidate.name, changed = parsed["name"], True
        if not candidate.phone and parsed.get("phone"):
            candidate.phone, changed = parsed["phone"], True
        if changed:
            candidate.save()
        return candidate
    return Candidate.objects.create(
        owner=owner, name=parsed.get("name", ""), email=email, phone=parsed.get("phone", ""))


@transaction.atomic
def save_screening(owner, parsed, ats_result, match_result, text, job, job_role, job_description,
                   filename="", file_bytes=None, is_sample=False):
    candidate = get_or_create_candidate(owner, parsed)
    screening = Screening(
        owner=owner, candidate=candidate, job=job, job_role=job_role,
        job_description=job_description, original_filename=filename,
        extracted_text=text, extracted_data=parsed,
        ats_score=ats_result["score"], ats_details=ats_result,
        match_score=match_result["score"], match_status=match_result["status"],
        match_details=match_result, analysis_method=match_result["method"],
        is_sample=is_sample,
    )
    if file_bytes is not None:
        screening.resume_file.save(filename or "resume", ContentFile(file_bytes), save=False)
    screening.save()
    return screening


def run_screening(owner, uploaded_file, job, job_role, job_description):
    """Validate + read the upload, analyse it and store everything.

    Raises extraction.ResumeError for invalid/unreadable files (nothing is saved).
    """
    data = uploaded_file.read()
    filename = os.path.basename(uploaded_file.name)
    text = extraction.extract_text(
        filename, data,
        allowed=tuple(settings.RESUME_ALLOWED_EXTENSIONS),
        max_mb=settings.RESUME_MAX_UPLOAD_MB,
    )
    parsed, ats_result, match_result = analyze_text(text, job_role, job_description, job)
    return save_screening(owner, parsed, ats_result, match_result, text, job, job_role,
                          job_description, filename=filename, file_bytes=data)
