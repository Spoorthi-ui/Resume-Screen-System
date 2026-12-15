import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Exists, OuterRef, Q, Subquery
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from . import constants as c
from .forms import CandidateForm, JobForm, ScreenForm
from .models import Candidate, Job, Screening
from .services.extraction import ResumeError
from .services.pipeline import run_screening


def _paginate(request, queryset, per_page=12):
    page = Paginator(queryset, per_page).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    return page, query.urlencode()


# ---------------------------------------------------------------- dashboard
@login_required
def dashboard(request):
    screenings = Screening.objects.filter(owner=request.user)
    by_status = dict(screenings.values_list("match_status").annotate(n=Count("id")))
    context = {
        "total": screenings.count(),
        "matching": by_status.get(c.MATCHING, 0),
        "partial": by_status.get(c.PARTIAL, 0),
        "not_matching": by_status.get(c.NOT_MATCHING, 0),
        "jobs_count": Job.objects.filter(owner=request.user).count(),
        "predefined_roles": len(c.JOB_ROLES),
        "candidates_count": Candidate.objects.filter(owner=request.user).count(),
        "recent": screenings.select_related("candidate")[:6],
        "recent_jobs": Job.objects.filter(owner=request.user)[:4],
        "chart": {
            "labels": ["Matching", "Partially Matching", "Not Matching"],
            "values": [by_status.get(c.MATCHING, 0), by_status.get(c.PARTIAL, 0), by_status.get(c.NOT_MATCHING, 0)],
            "colors": ["#16a34a", "#f59e0b", "#ef4444"],
        },
    }
    return render(request, "screening/dashboard.html", context)


# --------------------------------------------------------------------- jobs
@login_required
def job_list(request):
    jobs = Job.objects.filter(owner=request.user).annotate(screened=Count("screenings"))
    q = request.GET.get("q", "").strip()
    if q:
        jobs = jobs.filter(Q(title__icontains=q) | Q(location__icontains=q) | Q(required_skills__icontains=q))
    page, qs = _paginate(request, jobs)
    return render(request, "screening/job_list.html", {"page": page, "qs": qs, "q": q})


@login_required
def job_create(request):
    form = JobForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        job = form.save(commit=False)
        job.owner = request.user
        job.save()
        messages.success(request, f"Job “{job.title}” created.")
        return redirect("screening:job_list")
    return render(request, "screening/job_form.html", {"form": form, "heading": "Create job opening"})


@login_required
def job_update(request, pk):
    job = get_object_or_404(Job, pk=pk, owner=request.user)
    form = JobForm(request.POST or None, instance=job)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Job updated.")
        return redirect("screening:job_list")
    return render(request, "screening/job_form.html", {"form": form, "heading": f"Edit “{job.title}”", "job": job})


@login_required
def job_delete(request, pk):
    job = get_object_or_404(Job, pk=pk, owner=request.user)
    if request.method == "POST":
        job.delete()  # screenings keep their own copy of the role/description (SET_NULL)
        messages.success(request, "Job deleted.")
        return redirect("screening:job_list")
    return render(request, "screening/confirm_delete.html", {
        "title": "Delete job opening", "object_name": job.title,
        "warning": "Past screenings that used this job are kept.", "cancel_url": "screening:job_list"})


# ---------------------------------------------------------------- screening
@login_required
def screen(request):
    form = ScreenForm(request.POST or None, request.FILES or None, user=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            screening = run_screening(
                request.user, form.cleaned_data["resume"], form.cleaned_data.get("job"),
                form.cleaned_data["job_role"], form.cleaned_data["job_description"])
        except ResumeError as exc:
            form.add_error("resume", str(exc))
        else:
            messages.success(request, "Resume analysed successfully.")
            return redirect("screening:result", pk=screening.pk)
    jobs = Job.objects.filter(owner=request.user)
    return render(request, "screening/screen.html", {"form": form, "jobs": jobs})


@login_required
def result(request, pk):
    screening = get_object_or_404(Screening.objects.select_related("candidate", "job"), pk=pk, owner=request.user)
    return render(request, "screening/result.html", {
        "s": screening, "parsed": screening.extracted_data, "ats": screening.ats_details,
        "match": screening.match_details, "candidate": screening.candidate,
        "disclaimer": c.ATS_DISCLAIMER,
    })


@login_required
def resume_download(request, pk):
    screening = get_object_or_404(Screening, pk=pk, owner=request.user)
    if not screening.resume_file:
        raise Http404("No resume file stored for this record (sample data).")
    try:
        handle = screening.resume_file.open("rb")
    except FileNotFoundError:
        raise Http404("The stored resume file is missing.")
    return FileResponse(handle, as_attachment=True, filename=screening.original_filename or "resume")


def _remove_file(screening):
    if screening.resume_file:
        screening.resume_file.delete(save=False)


@login_required
def screening_delete(request, pk):
    screening = get_object_or_404(Screening, pk=pk, owner=request.user)
    if request.method == "POST":
        _remove_file(screening)
        screening.delete()
        messages.success(request, "Screening record deleted.")
        return redirect("screening:history")
    return render(request, "screening/confirm_delete.html", {
        "title": "Delete screening record", "object_name": f"{screening.candidate.display_name} - {screening.job_role}",
        "warning": "The stored resume file will also be removed.", "cancel_url": "screening:history"})


# --------------------------------------------------------------- candidates
CANDIDATE_SORTS = {
    "newest": ("-created_at",),
    "score_desc": ("-latest_match", "-created_at"),
    "score_asc": ("latest_match", "-created_at"),
    "ats_desc": ("-latest_ats", "-created_at"),
    "name": ("name",),
}


def _role_options(user):
    return list(Screening.objects.filter(owner=user).order_by("job_role")
                .values_list("job_role", flat=True).distinct())


@login_required
def candidate_list(request):
    latest = Screening.objects.filter(candidate=OuterRef("pk")).order_by("-created_at")
    qs = Candidate.objects.filter(owner=request.user).annotate(
        latest_match=Subquery(latest.values("match_score")[:1]),
        latest_ats=Subquery(latest.values("ats_score")[:1]),
        latest_role=Subquery(latest.values("job_role")[:1]),
        latest_result=Subquery(latest.values("match_status")[:1]),
        screening_count=Count("screenings"),
    )
    q = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    status = request.GET.get("status", "")
    sort = request.GET.get("sort", "newest")
    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(email__icontains=q))
    if role:
        qs = qs.filter(Exists(Screening.objects.filter(candidate=OuterRef("pk"), job_role=role)))
    if status in dict(c.STATUS_CHOICES):
        qs = qs.filter(status=status)
    qs = qs.order_by(*CANDIDATE_SORTS.get(sort, CANDIDATE_SORTS["newest"]))
    page, query = _paginate(request, qs)
    return render(request, "screening/candidate_list.html", {
        "page": page, "qs": query, "q": q, "role": role, "status": status, "sort": sort,
        "roles": _role_options(request.user), "statuses": c.STATUS_CHOICES,
        "sorts": [("newest", "Newest first"), ("score_desc", "Match score (high → low)"),
                  ("score_asc", "Match score (low → high)"), ("ats_desc", "ATS score (high → low)"),
                  ("name", "Name (A → Z)")],
    })


@login_required
def candidate_detail(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, owner=request.user)
    form = CandidateForm(request.POST or None, instance=candidate)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Candidate details saved.")
        return redirect("screening:candidate_detail", pk=candidate.pk)
    return render(request, "screening/candidate_detail.html", {
        "candidate": candidate, "form": form,
        "screenings": candidate.screenings.select_related("job").order_by("-created_at"),
    })


@login_required
def candidate_delete(request, pk):
    candidate = get_object_or_404(Candidate, pk=pk, owner=request.user)
    if request.method == "POST":
        for s in candidate.screenings.all():
            _remove_file(s)
        candidate.delete()
        messages.success(request, "Candidate and their screening records were deleted.")
        return redirect("screening:candidate_list")
    return render(request, "screening/confirm_delete.html", {
        "title": "Delete candidate", "object_name": candidate.display_name,
        "warning": "All of this candidate's screening records and uploaded resumes will be removed.",
        "cancel_url": "screening:candidate_list"})


# ------------------------------------------------------------------ history
def _history_queryset(request):
    qs = Screening.objects.filter(owner=request.user).select_related("candidate", "job")
    q = request.GET.get("q", "").strip()
    role = request.GET.get("role", "")
    match = request.GET.get("match", "")
    status = request.GET.get("status", "")
    if q:
        qs = qs.filter(Q(candidate__name__icontains=q) | Q(candidate__email__icontains=q)
                       | Q(original_filename__icontains=q))
    if role:
        qs = qs.filter(job_role=role)
    if match in dict(c.MATCH_CHOICES):
        qs = qs.filter(match_status=match)
    if status in dict(c.STATUS_CHOICES):
        qs = qs.filter(candidate__status=status)
    return qs, {"q": q, "role": role, "match": match, "status": status}


@login_required
def history(request):
    qs, filters = _history_queryset(request)
    page, query = _paginate(request, qs, per_page=15)
    return render(request, "screening/history.html", {
        "page": page, "qs": query, **filters, "roles": _role_options(request.user),
        "matches": c.MATCH_CHOICES, "statuses": c.STATUS_CHOICES,
    })


def _csv_safe(value):
    """Prevent spreadsheet formula injection from resume-derived text."""
    value = "" if value is None else str(value)
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


@login_required
def export_csv(request):
    qs, _ = _history_queryset(request)
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="screening_records.csv"'
    writer = csv.writer(response)
    writer.writerow(["Screened at", "Candidate", "Email", "Phone", "Job role", "ATS score",
                     "Job match score", "Match result", "Analysis method", "Application status",
                     "Resume file", "Sample data"])
    for s in qs:
        writer.writerow([
            s.created_at.strftime("%Y-%m-%d %H:%M"), _csv_safe(s.candidate.display_name),
            _csv_safe(s.candidate.email), _csv_safe(s.candidate.phone), _csv_safe(s.job_role),
            s.ats_score, s.match_score, s.get_match_status_display(), s.get_analysis_method_display(),
            s.candidate.get_status_display(), _csv_safe(s.original_filename), "yes" if s.is_sample else "no",
        ])
    return response


# ------------------------------------------------------------------ reports
@login_required
def reports(request):
    screenings = Screening.objects.filter(owner=request.user)
    total = screenings.count()

    roles = (screenings.values("job_role")
             .annotate(total=Count("id"), avg_match=Avg("match_score"),
                       matching=Count("id", filter=Q(match_status=c.MATCHING)))
             .order_by("-total"))
    role_rows = [{"role": r["job_role"], "total": r["total"], "matching": r["matching"],
                  "avg_match": round(r["avg_match"] or 0)} for r in roles]

    status_counts = dict(Candidate.objects.filter(owner=request.user)
                         .values_list("status").annotate(n=Count("id")))
    status_rows = [{"label": label, "value": status_counts.get(key, 0)} for key, label in c.STATUS_CHOICES]

    buckets = [("0-39", 0, 39), ("40-59", 40, 59), ("60-79", 60, 79), ("80-100", 80, 100)]
    ats_rows = [{"label": label, "value": screenings.filter(ats_score__gte=lo, ats_score__lte=hi).count()}
                for label, lo, hi in buckets]

    palette = ["#6d3fd9", "#1b2a5c", "#16a34a", "#f59e0b", "#ef4444", "#0ea5e9"]
    chart_data = {
        "status": {"labels": [r["label"] for r in status_rows], "values": [r["value"] for r in status_rows],
                   "colors": palette},
        "ats": {"labels": [r["label"] for r in ats_rows],
                "series": [{"name": "Resumes", "values": [r["value"] for r in ats_rows], "color": "#6d3fd9"}]},
        "roles": {"labels": [r["role"] for r in role_rows],
                  "series": [{"name": "Matching", "values": [r["matching"] for r in role_rows], "color": "#16a34a"},
                             {"name": "Screened", "values": [r["total"] for r in role_rows], "color": "#1b2a5c"}]},
        "avg": {"labels": [r["role"] for r in role_rows], "max": 100,
                "series": [{"name": "Avg match score", "values": [r["avg_match"] for r in role_rows], "color": "#6d3fd9"}]},
    }
    return render(request, "screening/reports.html", {
        "total": total, "role_rows": role_rows, "chart_data": chart_data,
        "avg_ats": round(screenings.aggregate(a=Avg("ats_score"))["a"] or 0),
        "avg_match": round(screenings.aggregate(a=Avg("match_score"))["a"] or 0),
        "candidates_count": Candidate.objects.filter(owner=request.user).count(),
    })


# ------------------------------------------------------------- error pages
def error_404(request, exception=None):
    return render(request, "404.html", status=404)


def error_500(request):
    return render(request, "500.html", status=500)
