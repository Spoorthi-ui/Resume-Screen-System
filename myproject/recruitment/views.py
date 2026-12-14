import os
import csv
import json
from io import StringIO

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib import messages
from django.http import HttpResponse, JsonResponse, FileResponse
from django.db.models import Count, Avg, Q
from django.core.paginator import Paginator
from django.conf import settings
from django.views.decorators.http import require_POST
from django.urls import reverse

from .models import (
    RecruiterProfile, Job, Candidate, ATSAnalysis, ScreeningResult,
    ApplicationStatusHistory, RecruiterNote, Interview, StandaloneATSCheck
)
from .forms import (
    RecruiterRegistrationForm, RecruiterLoginForm, JobForm, ResumeUploadForm,
    MultipleResumeUploadForm, ATSCheckForm, CandidateEditForm, StatusUpdateForm,
    InterviewForm, InterviewFeedbackForm, RecruiterNoteForm, ProfileUpdateForm,
    CandidateFilterForm
)
from .services.resume_parser import ResumeParser
from .services.ats_checker import ATSChecker
from .services.skill_extractor import SkillExtractor
from .services.candidate_ranker import CandidateRanker
from .services.semantic_matcher import SemanticMatcher


# ---------------------------------------------------------------------------
# Public / Auth
# ---------------------------------------------------------------------------

def landing(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    return render(request, 'landing.html')


def register_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RecruiterRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            RecruiterProfile.objects.create(
                user=user,
                company_name=form.cleaned_data.get('company_name', ''),
                designation=form.cleaned_data.get('designation', ''),
                phone=form.cleaned_data.get('phone', ''),
            )
            login(request, user)
            messages.success(request, 'Account created successfully. Welcome!')
            return redirect('dashboard')
    else:
        form = RecruiterRegistrationForm()
    return render(request, 'accounts/register.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')
    if request.method == 'POST':
        form = RecruiterLoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Welcome back, {user.first_name or user.username}!')
            return redirect('dashboard')
    else:
        form = RecruiterLoginForm()
    return render(request, 'accounts/login.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.info(request, 'You have been logged out.')
    return redirect('landing')


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------

@login_required
def dashboard(request):
    user = request.user
    jobs = Job.objects.filter(recruiter=user)
    candidates = Candidate.objects.filter(recruiter=user)

    stats = {
        'total_jobs': jobs.count(),
        'active_jobs': jobs.filter(status='active').count(),
        'total_candidates': candidates.count(),
        'total_resumes': candidates.exclude(resume_file='').count(),
        'screened': candidates.exclude(job_match_score__isnull=True).count(),
        'shortlisted': candidates.filter(status='shortlisted').count(),
        'interview': candidates.filter(status='interview_scheduled').count(),
        'selected': candidates.filter(status='selected').count(),
        'rejected': candidates.filter(status='rejected').count(),
        'awaiting': candidates.filter(status__in=['applied', 'under_review']).count(),
    }

    recent_candidates = candidates.select_related('job')[:8]
    recent_jobs = jobs[:5]
    status_dist = candidates.values('status').annotate(count=Count('id'))
    job_dist = candidates.filter(job__isnull=False).values('job__title').annotate(count=Count('id'))[:6]

    score_buckets = {
        'strong': candidates.filter(job_match_score__gte=80).count(),
        'moderate': candidates.filter(job_match_score__gte=60, job_match_score__lt=80).count(),
        'low': candidates.filter(job_match_score__lt=60).count(),
    }

    context = {
        'stats': stats,
        'recent_candidates': recent_candidates,
        'recent_jobs': recent_jobs,
        'status_dist': list(status_dist),
        'job_dist': list(job_dist),
        'score_buckets': score_buckets,
    }
    return render(request, 'dashboard.html', context)


# ---------------------------------------------------------------------------
# Module A: ATS Resume Checker
# ---------------------------------------------------------------------------

@login_required
def ats_checker_view(request):
    result = None
    if request.method == 'POST':
        form = ATSCheckForm(request.POST, request.FILES)
        if form.is_valid():
            resume_file = form.cleaned_data['resume']
            # Save temporarily
            os.makedirs(settings.MEDIA_ROOT / 'ats_checks', exist_ok=True)
            fname = resume_file.name
            save_path = settings.MEDIA_ROOT / 'ats_checks' / fname
            with open(save_path, 'wb+') as dest:
                for chunk in resume_file.chunks():
                    dest.write(chunk)

            checker = ATSChecker()
            analysis = checker.analyze_file(str(save_path))

            # Optional job match
            job_match = None
            job_title = form.cleaned_data.get('job_title', '')
            job_desc = form.cleaned_data.get('job_description', '')
            req_skills_raw = form.cleaned_data.get('required_skills', '')
            if job_desc or req_skills_raw:
                ranker = CandidateRanker()
                req_list = [s.strip() for s in req_skills_raw.split(',') if s.strip()]
                job_match = ranker.rank(
                    resume_text=analysis.get('parsed', {}).get('text') or '',
                    job_description=job_desc or job_title,
                    required_skills=req_list,
                    candidate_skills=analysis.get('skills', {}).get('all_keywords', []),
                )

            # Persist standalone check
            check = StandaloneATSCheck.objects.create(
                user=request.user,
                resume_file=f'ats_checks/{fname}',
                filename=fname,
                extracted_name=analysis.get('extracted_name', ''),
                extracted_email=analysis.get('extracted_email', ''),
                extracted_phone=analysis.get('extracted_phone', ''),
                overall_score=analysis['overall_score'],
                structure_score=analysis['structure_score'],
                formatting_score=analysis['formatting_score'],
                readability_score=analysis['readability_score'],
                section_score=analysis['section_score'],
                contact_score=analysis['contact_score'],
                keyword_score=analysis['keyword_score'],
                analysis_data=analysis,
                job_title=job_title,
                job_description=job_desc,
                job_match_score=job_match['overall_match_score'] if job_match else None,
            )
            result = {'analysis': analysis, 'job_match': job_match, 'check_id': check.id}
            messages.success(request, f"ATS analysis complete. Score: {analysis['overall_score']}/100")
    else:
        form = ATSCheckForm()

    return render(request, 'ats/resume_checker.html', {'form': form, 'result': result})


@login_required
def ats_result_view(request, pk):
    check = get_object_or_404(StandaloneATSCheck, pk=pk, user=request.user)
    analysis = check.analysis_data or {}
    job_match = None
    if check.job_match_score is not None:
        job_match = {'overall_match_score': check.job_match_score}
    return render(request, 'ats/analysis_results.html', {
        'check': check,
        'analysis': analysis,
        'job_match': job_match,
    })


# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------

@login_required
def create_job(request):
    if request.method == 'POST':
        form = JobForm(request.POST)
        if form.is_valid():
            job = form.save(commit=False)
            job.recruiter = request.user
            job.save()
            messages.success(request, f'Job "{job.title}" created successfully.')
            return redirect('manage_jobs')
    else:
        form = JobForm()
    return render(request, 'jobs/create_job.html', {'form': form, 'title': 'Create Job Opening'})


@login_required
def manage_jobs(request):
    jobs = Job.objects.filter(recruiter=request.user).annotate(cand_count=Count('candidates'))
    status_filter = request.GET.get('status', '')
    if status_filter:
        jobs = jobs.filter(status=status_filter)
    return render(request, 'jobs/manage_jobs.html', {'jobs': jobs, 'status_filter': status_filter})


@login_required
def job_detail(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    candidates = job.candidates.all().order_by('-job_match_score')
    return render(request, 'jobs/job_details.html', {'job': job, 'candidates': candidates})


@login_required
def edit_job(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    if request.method == 'POST':
        form = JobForm(request.POST, instance=job)
        if form.is_valid():
            form.save()
            messages.success(request, 'Job updated.')
            return redirect('job_detail', pk=job.pk)
    else:
        form = JobForm(instance=job)
    return render(request, 'jobs/create_job.html', {'form': form, 'title': 'Edit Job', 'job': job})


@login_required
@require_POST
def delete_job(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    title = job.title
    job.delete()
    messages.success(request, f'Job "{title}" deleted.')
    return redirect('manage_jobs')


@login_required
@require_POST
def toggle_job_status(request, pk):
    job = get_object_or_404(Job, pk=pk, recruiter=request.user)
    job.status = 'inactive' if job.status == 'active' else 'active'
    job.save()
    messages.success(request, f'Job status set to {job.status}.')
    return redirect('job_detail', pk=pk)


# ---------------------------------------------------------------------------
# Resume Upload & Candidate processing
# ---------------------------------------------------------------------------

def _process_resume_file(uploaded_file, user, job=None):
    """Parse, extract, ATS-score, and optionally job-match a single resume."""
    os.makedirs(settings.MEDIA_ROOT / 'resumes', exist_ok=True)
    fname = uploaded_file.name
    # Avoid path traversal
    fname = os.path.basename(fname)
    save_path = settings.MEDIA_ROOT / 'resumes' / fname
    # Unique name if exists
    base, ext = os.path.splitext(fname)
    counter = 1
    while save_path.exists():
        fname = f"{base}_{counter}{ext}"
        save_path = settings.MEDIA_ROOT / 'resumes' / fname
        counter += 1

    with open(save_path, 'wb+') as dest:
        for chunk in uploaded_file.chunks():
            dest.write(chunk)

    parser = ResumeParser()
    parsed = parser.parse(str(save_path))
    text = parsed.get('text', '')

    checker = ATSChecker()
    analysis = checker.analyze_text(
        text,
        formatting_signals=parsed.get('formatting_signals'),
        extraction_quality=parsed.get('extraction_quality', 'good'),
    )

    skills_data = analysis.get('skills', {})
    tech = skills_data.get('technical_skills', [])
    soft = skills_data.get('soft_skills', [])

    # Duplicate check by email
    email = analysis.get('extracted_email', '')
    if email and email != 'Not Available':
        existing = Candidate.objects.filter(recruiter=user, email=email)
        if job:
            existing = existing.filter(job=job)
        if existing.exists():
            return None, "duplicate"

    candidate = Candidate.objects.create(
        recruiter=user,
        job=job,
        name=analysis.get('extracted_name') if analysis.get('extracted_name') != 'Not Available' else fname,
        email=email if email != 'Not Available' else '',
        phone=analysis.get('extracted_phone', '') if analysis.get('extracted_phone') != 'Not Available' else '',
        skills=', '.join(tech),
        soft_skills=', '.join(soft),
        education='',  # filled later if needed
        resume_file=f'resumes/{fname}',
        raw_text=text,
        ats_score=analysis['overall_score'],
        status='applied',
    )

    ATSAnalysis.objects.create(
        candidate=candidate,
        resume_filename=fname,
        overall_score=analysis['overall_score'],
        structure_score=analysis['structure_score'],
        formatting_score=analysis['formatting_score'],
        readability_score=analysis['readability_score'],
        section_score=analysis['section_score'],
        contact_score=analysis['contact_score'],
        keyword_score=analysis['keyword_score'],
        has_contact_info=analysis['contact_score'] >= 50,
        has_summary='summary' in analysis.get('detected_sections', []),
        has_skills='skills' in analysis.get('detected_sections', []),
        has_experience='experience' in analysis.get('detected_sections', []),
        has_education='education' in analysis.get('detected_sections', []),
        has_certifications='certifications' in analysis.get('detected_sections', []),
        has_projects='projects' in analysis.get('detected_sections', []),
        detected_sections=', '.join(analysis.get('detected_sections', [])),
        missing_sections=', '.join(analysis.get('missing_sections', [])),
        formatting_issues='\n'.join(analysis.get('formatting_issues', [])),
        strengths='\n'.join(analysis.get('strengths', [])),
        improvements='\n'.join(analysis.get('improvements', [])),
        recommendations='\n'.join(analysis.get('recommendations', [])),
        keywords_found=', '.join(analysis.get('keywords_found', [])),
        raw_analysis=analysis,
    )

    # Job match if job provided
    if job:
        ranker = CandidateRanker()
        match = ranker.rank(
            resume_text=text,
            job_description=job.description,
            required_skills=job.get_required_skills_list(),
            preferred_skills=job.get_preferred_skills_list(),
            min_exp=job.min_experience,
            max_exp=job.max_experience,
            required_education=job.required_education,
            candidate_skills=tech + soft,
            candidate_exp_years=candidate.experience_years,
            candidate_education=candidate.education,
        )
        candidate.job_match_score = match['overall_match_score']
        candidate.save(update_fields=['job_match_score'])

        ScreeningResult.objects.update_or_create(
            candidate=candidate,
            job=job,
            defaults={
                'overall_match_score': match['overall_match_score'],
                'semantic_similarity': match['semantic_similarity'],
                'required_skills_score': match['required_skills_score'],
                'preferred_skills_score': match['preferred_skills_score'],
                'experience_score': match['experience_score'],
                'education_score': match['education_score'],
                'matched_skills': ', '.join(match.get('matched_skills', [])),
                'missing_required_skills': ', '.join(match.get('missing_required', [])),
                'missing_preferred_skills': ', '.join(match.get('missing_preferred', [])),
                'strengths': '\n'.join(match.get('strengths', [])),
                'areas_for_review': '\n'.join(match.get('areas_for_review', [])),
                'ai_summary': match.get('ai_summary', ''),
                'detailed_analysis': match,
            }
        )

    ApplicationStatusHistory.objects.create(
        candidate=candidate,
        previous_status='',
        new_status='applied',
        changed_by=user,
        notes='Resume uploaded',
    )
    return candidate, "ok"


@login_required
def upload_resume(request):
    if request.method == 'POST':
        form = MultipleResumeUploadForm(request.user, request.POST, request.FILES)
        # Handle multiple files
        files = request.FILES.getlist('resumes')
        if not files:
            messages.error(request, 'Please select at least one resume file.')
        else:
            job_id = request.POST.get('job')
            job = None
            if job_id:
                job = get_object_or_404(Job, pk=job_id, recruiter=request.user)

            success = 0
            duplicates = 0
            errors = 0
            for f in files:
                ext = os.path.splitext(f.name)[1].lower()
                if ext not in {'.pdf', '.docx', '.doc'}:
                    errors += 1
                    continue
                if f.size > 10 * 1024 * 1024:
                    errors += 1
                    continue
                cand, status = _process_resume_file(f, request.user, job)
                if status == 'ok':
                    success += 1
                elif status == 'duplicate':
                    duplicates += 1
                else:
                    errors += 1

            if success:
                messages.success(request, f'{success} resume(s) processed successfully.')
            if duplicates:
                messages.warning(request, f'{duplicates} duplicate(s) skipped.')
            if errors:
                messages.error(request, f'{errors} file(s) failed validation or processing.')
            if success and job:
                return redirect('job_detail', pk=job.pk)
            return redirect('candidate_list')
    else:
        form = MultipleResumeUploadForm(user=request.user)

    return render(request, 'candidates/upload_resume.html', {'form': form})


@login_required
def run_ai_screening(request, job_id):
    """Re-run matching for all candidates of a job."""
    job = get_object_or_404(Job, pk=job_id, recruiter=request.user)
    candidates = job.candidates.all()
    ranker = CandidateRanker()
    updated = 0
    for cand in candidates:
        match = ranker.rank(
            resume_text=cand.raw_text,
            job_description=job.description,
            required_skills=job.get_required_skills_list(),
            preferred_skills=job.get_preferred_skills_list(),
            min_exp=job.min_experience,
            max_exp=job.max_experience,
            required_education=job.required_education,
            candidate_skills=cand.get_skills_list(),
            candidate_exp_years=cand.experience_years,
            candidate_education=cand.education,
        )
        cand.job_match_score = match['overall_match_score']
        cand.save(update_fields=['job_match_score'])
        ScreeningResult.objects.update_or_create(
            candidate=cand, job=job,
            defaults={
                'overall_match_score': match['overall_match_score'],
                'semantic_similarity': match['semantic_similarity'],
                'required_skills_score': match['required_skills_score'],
                'preferred_skills_score': match['preferred_skills_score'],
                'experience_score': match['experience_score'],
                'education_score': match['education_score'],
                'matched_skills': ', '.join(match.get('matched_skills', [])),
                'missing_required_skills': ', '.join(match.get('missing_required', [])),
                'missing_preferred_skills': ', '.join(match.get('missing_preferred', [])),
                'strengths': '\n'.join(match.get('strengths', [])),
                'areas_for_review': '\n'.join(match.get('areas_for_review', [])),
                'ai_summary': match.get('ai_summary', ''),
                'detailed_analysis': match,
            }
        )
        updated += 1
    messages.success(request, f'AI screening completed for {updated} candidate(s).')
    return redirect('job_detail', pk=job.pk)


# ---------------------------------------------------------------------------
# Candidates
# ---------------------------------------------------------------------------

@login_required
def candidate_list(request):
    qs = Candidate.objects.filter(recruiter=request.user).select_related('job')
    form = CandidateFilterForm(user=request.user, data=request.GET or None)

    if form.is_valid():
        q = form.cleaned_data.get('q')
        job = form.cleaned_data.get('job')
        status = form.cleaned_data.get('status')
        min_score = form.cleaned_data.get('min_score')
        if q:
            qs = qs.filter(
                Q(name__icontains=q) | Q(email__icontains=q) | Q(skills__icontains=q)
            )
        if job:
            qs = qs.filter(job=job)
        if status:
            qs = qs.filter(status=status)
        if min_score is not None:
            qs = qs.filter(job_match_score__gte=min_score)

    sort = request.GET.get('sort', '-job_match_score')
    allowed = {'job_match_score', '-job_match_score', 'application_date', '-application_date', 'name', '-name', 'ats_score', '-ats_score'}
    if sort in allowed:
        qs = qs.order_by(sort)

    paginator = Paginator(qs, 15)
    page = request.GET.get('page')
    candidates = paginator.get_page(page)

    return render(request, 'candidates/candidate_list.html', {
        'candidates': candidates,
        'form': form,
        'sort': sort,
    })


@login_required
def candidate_profile(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    ats = getattr(candidate, 'ats_analysis', None)
    screening = candidate.screening_results.first()
    notes = candidate.notes.select_related('recruiter').all()
    history = candidate.status_history.select_related('changed_by').all()
    interviews = candidate.interviews.all()

    status_form = StatusUpdateForm(initial={'status': candidate.status})
    note_form = RecruiterNoteForm()

    return render(request, 'candidates/candidate_profile.html', {
        'candidate': candidate,
        'ats': ats,
        'screening': screening,
        'notes': notes,
        'history': history,
        'interviews': interviews,
        'status_form': status_form,
        'note_form': note_form,
    })


@login_required
def edit_candidate(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    if request.method == 'POST':
        form = CandidateEditForm(request.POST, instance=candidate)
        if form.is_valid():
            form.save()
            messages.success(request, 'Candidate updated.')
            return redirect('candidate_profile', pk=pk)
    else:
        form = CandidateEditForm(instance=candidate)
    return render(request, 'candidates/edit_candidate.html', {'form': form, 'candidate': candidate})


@login_required
@require_POST
def update_candidate_status(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    form = StatusUpdateForm(request.POST)
    if form.is_valid():
        old = candidate.status
        new = form.cleaned_data['status']
        if old != new:
            candidate.status = new
            candidate.save(update_fields=['status', 'updated_at'])
            ApplicationStatusHistory.objects.create(
                candidate=candidate,
                previous_status=old,
                new_status=new,
                changed_by=request.user,
                notes=form.cleaned_data.get('notes', ''),
            )
            messages.success(request, f'Status updated to {candidate.get_status_display()}.')
    return redirect('candidate_profile', pk=pk)


@login_required
@require_POST
def add_note(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    form = RecruiterNoteForm(request.POST)
    if form.is_valid():
        note = form.save(commit=False)
        note.candidate = candidate
        note.recruiter = request.user
        note.save()
        messages.success(request, 'Note added.')
    return redirect('candidate_profile', pk=pk)


@login_required
@require_POST
def delete_candidate(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    name = candidate.name
    candidate.delete()
    messages.success(request, f'Candidate "{name}" deleted.')
    return redirect('candidate_list')


@login_required
def download_resume(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    if not candidate.resume_file:
        messages.error(request, 'No resume file available.')
        return redirect('candidate_profile', pk=pk)
    return FileResponse(candidate.resume_file.open('rb'), as_attachment=True, filename=candidate.resume_filename)


@login_required
def shortlisted_candidates(request):
    candidates = Candidate.objects.filter(
        recruiter=request.user, status='shortlisted'
    ).select_related('job').order_by('-job_match_score')
    return render(request, 'candidates/shortlisted.html', {'candidates': candidates})


@login_required
def screening_results(request, pk):
    """Detailed AI screening for one candidate."""
    candidate = get_object_or_404(Candidate, pk=pk, recruiter=request.user)
    screening = candidate.screening_results.first()
    ats = getattr(candidate, 'ats_analysis', None)
    return render(request, 'candidates/screening_results.html', {
        'candidate': candidate,
        'screening': screening,
        'ats': ats,
    })


# ---------------------------------------------------------------------------
# Interviews
# ---------------------------------------------------------------------------

@login_required
def interview_list(request):
    interviews = Interview.objects.filter(scheduled_by=request.user).select_related('candidate', 'job')
    status_filter = request.GET.get('status', '')
    if status_filter:
        interviews = interviews.filter(status=status_filter)
    return render(request, 'interviews/interview_list.html', {
        'interviews': interviews,
        'status_filter': status_filter,
    })


@login_required
def schedule_interview(request):
    if request.method == 'POST':
        form = InterviewForm(request.user, request.POST)
        if form.is_valid():
            interview = form.save(commit=False)
            interview.scheduled_by = request.user
            interview.save()
            # Update candidate status
            cand = interview.candidate
            if cand.status not in ('selected', 'rejected'):
                old = cand.status
                cand.status = 'interview_scheduled'
                cand.save(update_fields=['status'])
                ApplicationStatusHistory.objects.create(
                    candidate=cand, previous_status=old,
                    new_status='interview_scheduled', changed_by=request.user,
                    notes=f'Interview scheduled for {interview.interview_date}'
                )
            messages.success(request, 'Interview scheduled.')
            return redirect('interview_list')
    else:
        initial = {}
        cand_id = request.GET.get('candidate')
        if cand_id:
            initial['candidate'] = cand_id
        form = InterviewForm(user=request.user, initial=initial)
    return render(request, 'interviews/schedule_interview.html', {'form': form})


@login_required
def interview_detail(request, pk):
    interview = get_object_or_404(Interview, pk=pk, scheduled_by=request.user)
    if request.method == 'POST':
        form = InterviewFeedbackForm(request.POST, instance=interview)
        if form.is_valid():
            form.save()
            messages.success(request, 'Interview updated.')
            return redirect('interview_list')
    else:
        form = InterviewFeedbackForm(instance=interview)
    return render(request, 'interviews/interview_detail.html', {
        'interview': interview, 'form': form
    })


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

@login_required
def reports(request):
    user = request.user
    candidates = Candidate.objects.filter(recruiter=user)
    jobs = Job.objects.filter(recruiter=user)

    stats = {
        'total_jobs': jobs.count(),
        'total_applications': candidates.count(),
        'screened': candidates.exclude(job_match_score__isnull=True).count(),
        'shortlisted': candidates.filter(status='shortlisted').count(),
        'interviews': Interview.objects.filter(scheduled_by=user).count(),
        'selected': candidates.filter(status='selected').count(),
        'rejected': candidates.filter(status='rejected').count(),
    }

    job_dist = list(
        candidates.filter(job__isnull=False)
        .values('job__title')
        .annotate(count=Count('id'))
        .order_by('-count')[:10]
    )
    status_dist = list(candidates.values('status').annotate(count=Count('id')))
    match_dist = {
        'strong': candidates.filter(job_match_score__gte=80).count(),
        'moderate': candidates.filter(job_match_score__gte=60, job_match_score__lt=80).count(),
        'low': candidates.filter(job_match_score__lt=60).exclude(job_match_score__isnull=True).count(),
        'unscored': candidates.filter(job_match_score__isnull=True).count(),
    }
    ats_dist = {
        'strong': candidates.filter(ats_score__gte=80).count(),
        'moderate': candidates.filter(ats_score__gte=60, ats_score__lt=80).count(),
        'low': candidates.filter(ats_score__lt=60).exclude(ats_score__isnull=True).count(),
    }

    return render(request, 'reports/analytics.html', {
        'stats': stats,
        'job_dist': job_dist,
        'status_dist': status_dist,
        'match_dist': match_dist,
        'ats_dist': ats_dist,
    })


@login_required
def export_candidates_csv(request):
    candidates = Candidate.objects.filter(recruiter=request.user).select_related('job')
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="candidates_export.csv"'
    writer = csv.writer(response)
    writer.writerow([
        'Name', 'Email', 'Phone', 'Job', 'Skills', 'Experience Years',
        'ATS Score', 'Job Match Score', 'Status', 'Application Date'
    ])
    for c in candidates:
        writer.writerow([
            c.name, c.email, c.phone,
            c.job.title if c.job else '',
            c.skills, c.experience_years or '',
            c.ats_score or '', c.job_match_score or '',
            c.get_status_display(),
            c.application_date.strftime('%Y-%m-%d %H:%M') if c.application_date else '',
        ])
    return response


# ---------------------------------------------------------------------------
# Profile
# ---------------------------------------------------------------------------

@login_required
def profile_view(request):
    profile, _ = RecruiterProfile.objects.get_or_create(user=request.user)
    if request.method == 'POST':
        form = ProfileUpdateForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            request.user.first_name = form.cleaned_data['first_name']
            request.user.last_name = form.cleaned_data['last_name']
            request.user.email = form.cleaned_data['email']
            request.user.save()
            messages.success(request, 'Profile updated.')
            return redirect('profile')
    else:
        form = ProfileUpdateForm(instance=profile, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })
    return render(request, 'accounts/profile.html', {'form': form, 'profile': profile})


@login_required
def change_password(request):
    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            update_session_auth_hash(request, user)
            messages.success(request, 'Password changed successfully.')
            return redirect('profile')
    else:
        form = PasswordChangeForm(request.user)
        for field in form.fields.values():
            field.widget.attrs['class'] = 'form-control'
    return render(request, 'accounts/change_password.html', {'form': form})
