import os

from django import forms
from django.conf import settings

from . import constants as c
from .models import Candidate, Job


class JobForm(forms.ModelForm):
    class Meta:
        model = Job
        fields = ["title", "description", "required_skills", "preferred_skills",
                  "min_experience_years", "education_required", "location"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "required_skills": forms.Textarea(attrs={"rows": 2, "placeholder": "Python, Django, SQL"}),
            "preferred_skills": forms.Textarea(attrs={"rows": 2, "placeholder": "Docker, AWS"}),
        }
        labels = {"min_experience_years": "Minimum experience (years)", "education_required": "Education required"}

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 3:
            raise forms.ValidationError("Job title must be at least 3 characters.")
        return title


class ScreenForm(forms.Form):
    """Upload a resume and choose an existing job OR a predefined role + description."""

    resume = forms.FileField(label="Candidate resume (PDF or DOCX)")
    job = forms.ModelChoiceField(
        queryset=Job.objects.none(), required=False, empty_label="— No saved job (use role below) —",
        label="Saved job opening",
        help_text="Optional. If chosen, its description and skills are used for matching.")
    job_role = forms.ChoiceField(
        choices=[("", "— Select a role —")] + c.ROLE_CHOICES, required=False, label="Job role")
    job_description = forms.CharField(
        widget=forms.Textarea(attrs={"rows": 8, "placeholder": "Paste the job description here…"}),
        required=False, label="Job description",
        help_text="Optional but recommended. If empty, default skills for the selected role are used.")

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["job"].queryset = Job.objects.filter(owner=user) if user else Job.objects.none()

    def clean_resume(self):
        f = self.cleaned_data["resume"]
        ext = os.path.splitext(f.name)[1].lower()
        if ext not in settings.RESUME_ALLOWED_EXTENSIONS:
            raise forms.ValidationError("Unsupported file type. Please upload a PDF or DOCX resume.")
        if f.size > settings.RESUME_MAX_UPLOAD_MB * 1024 * 1024:
            raise forms.ValidationError(f"File too large. Maximum size is {settings.RESUME_MAX_UPLOAD_MB} MB.")
        if f.size == 0:
            raise forms.ValidationError("The uploaded file is empty.")
        return f

    def clean(self):
        data = super().clean()
        job = data.get("job")
        if job:
            data["job_role"] = job.title
            data["job_description"] = (data.get("job_description") or "").strip() or job.description
        else:
            if not data.get("job_role"):
                self.add_error("job_role", "Select a job role or choose a saved job.")
            data["job_description"] = (data.get("job_description") or "").strip()
        return data


class CandidateForm(forms.ModelForm):
    class Meta:
        model = Candidate
        fields = ["name", "email", "phone", "status", "notes"]
        widgets = {"notes": forms.Textarea(attrs={"rows": 5, "placeholder": "Recruiter notes (private)…"})}
