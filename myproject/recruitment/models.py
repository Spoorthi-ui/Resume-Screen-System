from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator, MaxValueValidator
import os


class RecruiterProfile(models.Model):
    """Extended profile for recruiters."""
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='recruiter_profile')
    company_name = models.CharField(max_length=200, blank=True)
    designation = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=20, blank=True)
    department = models.CharField(max_length=100, blank=True)
    profile_picture = models.ImageField(upload_to='profiles/', blank=True, null=True)
    bio = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user.get_full_name() or self.user.username} - {self.company_name}"

    @property
    def full_name(self):
        return self.user.get_full_name() or self.user.username


class Job(models.Model):
    """Job opening created by a recruiter."""
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('inactive', 'Inactive'),
        ('closed', 'Closed'),
        ('draft', 'Draft'),
    ]
    EMPLOYMENT_TYPE_CHOICES = [
        ('full_time', 'Full Time'),
        ('part_time', 'Part Time'),
        ('contract', 'Contract'),
        ('internship', 'Internship'),
        ('remote', 'Remote'),
    ]

    recruiter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='jobs')
    title = models.CharField(max_length=200)
    department = models.CharField(max_length=100, blank=True)
    description = models.TextField()
    required_skills = models.TextField(help_text="Comma-separated required skills")
    preferred_skills = models.TextField(blank=True, help_text="Comma-separated preferred skills")
    min_experience = models.PositiveIntegerField(default=0, help_text="Years")
    max_experience = models.PositiveIntegerField(default=10, help_text="Years")
    required_education = models.CharField(max_length=200, blank=True)
    location = models.CharField(max_length=200, blank=True)
    employment_type = models.CharField(max_length=20, choices=EMPLOYMENT_TYPE_CHOICES, default='full_time')
    vacancies = models.PositiveIntegerField(default=1)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    application_deadline = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    def get_required_skills_list(self):
        if not self.required_skills:
            return []
        return [s.strip() for s in self.required_skills.split(',') if s.strip()]

    def get_preferred_skills_list(self):
        if not self.preferred_skills:
            return []
        return [s.strip() for s in self.preferred_skills.split(',') if s.strip()]

    @property
    def candidate_count(self):
        return self.candidates.count()

    @property
    def is_active(self):
        return self.status == 'active'


class Candidate(models.Model):
    """Candidate extracted from resume or manually entered."""
    STATUS_CHOICES = [
        ('applied', 'Applied'),
        ('under_review', 'Under Review'),
        ('shortlisted', 'Shortlisted'),
        ('interview_scheduled', 'Interview Scheduled'),
        ('selected', 'Selected'),
        ('rejected', 'Rejected'),
    ]

    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='candidates', null=True, blank=True)
    recruiter = models.ForeignKey(User, on_delete=models.CASCADE, related_name='candidates')
    name = models.CharField(max_length=200)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    location = models.CharField(max_length=200, blank=True)
    skills = models.TextField(blank=True, help_text="Comma-separated skills")
    soft_skills = models.TextField(blank=True)
    education = models.TextField(blank=True)
    experience_years = models.FloatField(null=True, blank=True)
    work_experience = models.TextField(blank=True)
    previous_companies = models.TextField(blank=True)
    certifications = models.TextField(blank=True)
    projects = models.TextField(blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='applied')
    ats_score = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    job_match_score = models.FloatField(null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)])
    resume_file = models.FileField(upload_to='resumes/', blank=True, null=True)
    raw_text = models.TextField(blank=True)
    application_date = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_duplicate = models.BooleanField(default=False)

    class Meta:
        ordering = ['-job_match_score', '-application_date']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['job_match_score']),
            models.Index(fields=['email']),
        ]

    def __str__(self):
        return self.name or "Unknown Candidate"

    def get_skills_list(self):
        if not self.skills:
            return []
        return [s.strip() for s in self.skills.split(',') if s.strip()]

    def get_status_display_class(self):
        mapping = {
            'applied': 'secondary',
            'under_review': 'info',
            'shortlisted': 'primary',
            'interview_scheduled': 'warning',
            'selected': 'success',
            'rejected': 'danger',
        }
        return mapping.get(self.status, 'secondary')

    @property
    def resume_filename(self):
        if self.resume_file:
            return os.path.basename(self.resume_file.name)
        return "No file"


class ATSAnalysis(models.Model):
    """ATS compatibility analysis for a resume."""
    candidate = models.OneToOneField(Candidate, on_delete=models.CASCADE, related_name='ats_analysis', null=True, blank=True)
    resume_filename = models.CharField(max_length=255, blank=True)
    overall_score = models.FloatField(default=0)
    structure_score = models.FloatField(default=0)
    formatting_score = models.FloatField(default=0)
    readability_score = models.FloatField(default=0)
    section_score = models.FloatField(default=0)
    contact_score = models.FloatField(default=0)
    keyword_score = models.FloatField(default=0)
    has_contact_info = models.BooleanField(default=False)
    has_summary = models.BooleanField(default=False)
    has_skills = models.BooleanField(default=False)
    has_experience = models.BooleanField(default=False)
    has_education = models.BooleanField(default=False)
    has_certifications = models.BooleanField(default=False)
    has_projects = models.BooleanField(default=False)
    detected_sections = models.TextField(blank=True)
    missing_sections = models.TextField(blank=True)
    formatting_issues = models.TextField(blank=True)
    strengths = models.TextField(blank=True)
    improvements = models.TextField(blank=True)
    recommendations = models.TextField(blank=True)
    keywords_found = models.TextField(blank=True)
    raw_analysis = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"ATS Analysis - Score: {self.overall_score}"

    def get_score_label(self):
        if self.overall_score >= 80:
            return "Strong ATS Compatibility"
        elif self.overall_score >= 60:
            return "Moderate ATS Compatibility"
        return "Needs Improvement"

    def get_score_class(self):
        if self.overall_score >= 80:
            return "success"
        elif self.overall_score >= 60:
            return "warning"
        return "danger"


class ScreeningResult(models.Model):
    """AI screening result comparing candidate to a job."""
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='screening_results')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='screening_results')
    overall_match_score = models.FloatField(default=0)
    semantic_similarity = models.FloatField(default=0)
    required_skills_score = models.FloatField(default=0)
    preferred_skills_score = models.FloatField(default=0)
    experience_score = models.FloatField(default=0)
    education_score = models.FloatField(default=0)
    matched_skills = models.TextField(blank=True)
    missing_required_skills = models.TextField(blank=True)
    missing_preferred_skills = models.TextField(blank=True)
    strengths = models.TextField(blank=True)
    areas_for_review = models.TextField(blank=True)
    ai_summary = models.TextField(blank=True)
    detailed_analysis = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ['candidate', 'job']
        ordering = ['-overall_match_score']

    def __str__(self):
        return f"{self.candidate.name} vs {self.job.title}: {self.overall_match_score}"

    def get_match_label(self):
        if self.overall_match_score >= 80:
            return "Strong Match"
        elif self.overall_match_score >= 60:
            return "Moderate Match"
        return "Low Match"

    def get_match_class(self):
        if self.overall_match_score >= 80:
            return "success"
        elif self.overall_match_score >= 60:
            return "warning"
        return "danger"


class ApplicationStatusHistory(models.Model):
    """Track status changes for candidates."""
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='status_history')
    previous_status = models.CharField(max_length=30, blank=True)
    new_status = models.CharField(max_length=30)
    changed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    notes = models.TextField(blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-changed_at']
        verbose_name_plural = "Application status histories"

    def __str__(self):
        return f"{self.candidate.name}: {self.previous_status} -> {self.new_status}"


class RecruiterNote(models.Model):
    """Notes added by recruiters on candidates."""
    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='notes')
    recruiter = models.ForeignKey(User, on_delete=models.CASCADE)
    note = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Note by {self.recruiter.username} on {self.candidate.name}"


class Interview(models.Model):
    """Interview scheduling and management."""
    STATUS_CHOICES = [
        ('scheduled', 'Scheduled'),
        ('completed', 'Completed'),
        ('rescheduled', 'Rescheduled'),
        ('cancelled', 'Cancelled'),
    ]
    TYPE_CHOICES = [
        ('phone', 'Phone Screen'),
        ('video', 'Video Interview'),
        ('onsite', 'On-site Interview'),
        ('technical', 'Technical Interview'),
        ('hr', 'HR Interview'),
        ('final', 'Final Round'),
    ]

    candidate = models.ForeignKey(Candidate, on_delete=models.CASCADE, related_name='interviews')
    job = models.ForeignKey(Job, on_delete=models.CASCADE, related_name='interviews', null=True, blank=True)
    scheduled_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='scheduled_interviews')
    interview_date = models.DateField()
    interview_time = models.TimeField()
    interview_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='video')
    interviewer_name = models.CharField(max_length=200, blank=True)
    interviewer_email = models.EmailField(blank=True)
    location_or_link = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='scheduled')
    notes = models.TextField(blank=True)
    feedback = models.TextField(blank=True)
    rating = models.PositiveIntegerField(null=True, blank=True, validators=[MinValueValidator(1), MaxValueValidator(5)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['interview_date', 'interview_time']

    def __str__(self):
        return f"Interview: {self.candidate.name} on {self.interview_date}"


class StandaloneATSCheck(models.Model):
    """For ATS checks without creating a full candidate (Module A standalone)."""
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='ats_checks', null=True, blank=True)
    resume_file = models.FileField(upload_to='ats_checks/')
    filename = models.CharField(max_length=255)
    extracted_name = models.CharField(max_length=200, blank=True)
    extracted_email = models.CharField(max_length=200, blank=True)
    extracted_phone = models.CharField(max_length=50, blank=True)
    overall_score = models.FloatField(default=0)
    structure_score = models.FloatField(default=0)
    formatting_score = models.FloatField(default=0)
    readability_score = models.FloatField(default=0)
    section_score = models.FloatField(default=0)
    contact_score = models.FloatField(default=0)
    keyword_score = models.FloatField(default=0)
    analysis_data = models.JSONField(default=dict, blank=True)
    job_title = models.CharField(max_length=200, blank=True)
    job_description = models.TextField(blank=True)
    job_match_score = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"ATS Check: {self.filename} - {self.overall_score}"
