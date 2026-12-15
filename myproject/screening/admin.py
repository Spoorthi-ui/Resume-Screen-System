from django.contrib import admin

from .models import Candidate, Job, Screening


@admin.register(Job)
class JobAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "location", "created_at")
    search_fields = ("title", "owner__username")


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("display_name", "email", "status", "owner", "created_at")
    list_filter = ("status",)
    search_fields = ("name", "email")


@admin.register(Screening)
class ScreeningAdmin(admin.ModelAdmin):
    list_display = ("candidate", "job_role", "ats_score", "match_score", "match_status", "is_sample", "created_at")
    list_filter = ("match_status", "analysis_method", "is_sample")
