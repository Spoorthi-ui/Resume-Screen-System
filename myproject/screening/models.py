import os
import uuid

from django.conf import settings
from django.db import models
from django.urls import reverse

from . import constants as c


def resume_upload_path(instance, filename):
    """Store each resume under a per-recruiter folder with a random file name."""
    ext = os.path.splitext(filename)[1].lower()
    return f"resumes/user_{instance.owner_id}/{uuid.uuid4().hex}{ext}"


class Job(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="jobs")
    title = models.CharField(max_length=150)
    description = models.TextField()
    required_skills = models.TextField(blank=True, help_text="Comma-separated, e.g. Python, Django, SQL")
    preferred_skills = models.TextField(blank=True, help_text="Comma-separated, optional")
    min_experience_years = models.PositiveSmallIntegerField(default=0, help_text="Minimum years of experience")
    education_required = models.CharField(max_length=200, blank=True, help_text="e.g. B.Tech / BCA / MCA")
    location = models.CharField(max_length=150, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("screening:job_list")

    @staticmethod
    def split_skills(text):
        return [s.strip() for s in (text or "").replace("\n", ",").split(",") if s.strip()]

    @property
    def required_list(self):
        return self.split_skills(self.required_skills)

    @property
    def preferred_list(self):
        return self.split_skills(self.preferred_skills)


class Candidate(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="candidates")
    name = models.CharField(max_length=150, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=40, blank=True)
    status = models.CharField(max_length=20, choices=c.STATUS_CHOICES, default=c.STATUS_APPLIED)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.display_name

    @property
    def display_name(self):
        # Never invent a name: show a clear placeholder when none was detected.
        return self.name or "Name not detected"

    @property
    def latest_screening(self):
        return self.screenings.order_by("-created_at").first()


class Screening(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="screenings")
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name="screenings")
    job = models.ForeignKey(Job, on_delete=models.SET_NULL, null=True, blank=True, related_name="screenings")
    job_role = models.CharField(max_length=150)
    job_description = models.TextField(blank=True)

    resume_file = models.FileField(upload_to=resume_upload_path, blank=True, null=True)
    original_filename = models.CharField(max_length=255, blank=True)
    extracted_text = models.TextField(blank=True)
    extracted_data = models.JSONField(default=dict, blank=True)

    ats_score = models.PositiveSmallIntegerField(default=0)
    ats_details = models.JSONField(default=dict, blank=True)

    match_score = models.PositiveSmallIntegerField(default=0)
    match_status = models.CharField(max_length=20, choices=c.MATCH_CHOICES, default=c.NOT_MATCHING)
    match_details = models.JSONField(default=dict, blank=True)
    analysis_method = models.CharField(max_length=20, choices=c.METHOD_CHOICES, default=c.METHOD_KEYWORD)

    is_sample = models.BooleanField(default=False, help_text="True for seeded demo records")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.candidate.display_name} / {self.job_role}"

    def get_absolute_url(self):
        return reverse("screening:result", args=[self.pk])

    @property
    def used_ai(self):
        return self.analysis_method == c.METHOD_AI
