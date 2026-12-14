from django.contrib import admin
from .models import (
    RecruiterProfile, Job, Candidate, ATSAnalysis, ScreeningResult,
    ApplicationStatusHistory, RecruiterNote, Interview, StandaloneATSCheck
)


@admin.register(RecruiterProfile)
class RecruiterProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'company_name', 'designation', 'phone']
    search_fields = ['user__username', 'company_name']


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ['title', 'recruiter', 'status', 'location', 'created_at']
    list_filter = ['status', 'employment_type']
    search_fields = ['title', 'department']


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ['name', 'email', 'job', 'status', 'ats_score', 'job_match_score', 'application_date']
    list_filter = ['status']
    search_fields = ['name', 'email', 'skills']


@admin.register(ATSAnalysis)
class ATSAnalysisAdmin(admin.ModelAdmin):
    list_display = ['resume_filename', 'overall_score', 'candidate', 'created_at']


@admin.register(ScreeningResult)
class ScreeningResultAdmin(admin.ModelAdmin):
    list_display = ['candidate', 'job', 'overall_match_score', 'created_at']


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ['candidate', 'interview_date', 'interview_type', 'status']
    list_filter = ['status', 'interview_type']


admin.site.register(ApplicationStatusHistory)
admin.site.register(RecruiterNote)
admin.site.register(StandaloneATSCheck)
