import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

import screening.models
from screening import constants as c


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="Job",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("title", models.CharField(max_length=150)),
                ("description", models.TextField()),
                ("required_skills", models.TextField(blank=True, help_text="Comma-separated, e.g. Python, Django, SQL")),
                ("preferred_skills", models.TextField(blank=True, help_text="Comma-separated, optional")),
                ("min_experience_years", models.PositiveSmallIntegerField(default=0, help_text="Minimum years of experience")),
                ("education_required", models.CharField(blank=True, help_text="e.g. B.Tech / BCA / MCA", max_length=200)),
                ("location", models.CharField(blank=True, max_length=150)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="jobs", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Candidate",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(blank=True, max_length=150)),
                ("email", models.EmailField(blank=True, max_length=254)),
                ("phone", models.CharField(blank=True, max_length=40)),
                ("status", models.CharField(choices=c.STATUS_CHOICES, default="applied", max_length=20)),
                ("notes", models.TextField(blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="candidates", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="Screening",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("job_role", models.CharField(max_length=150)),
                ("job_description", models.TextField(blank=True)),
                ("resume_file", models.FileField(blank=True, null=True, upload_to=screening.models.resume_upload_path)),
                ("original_filename", models.CharField(blank=True, max_length=255)),
                ("extracted_text", models.TextField(blank=True)),
                ("extracted_data", models.JSONField(blank=True, default=dict)),
                ("ats_score", models.PositiveSmallIntegerField(default=0)),
                ("ats_details", models.JSONField(blank=True, default=dict)),
                ("match_score", models.PositiveSmallIntegerField(default=0)),
                ("match_status", models.CharField(choices=c.MATCH_CHOICES, default="not_matching", max_length=20)),
                ("match_details", models.JSONField(blank=True, default=dict)),
                ("analysis_method", models.CharField(choices=c.METHOD_CHOICES, default="keyword", max_length=20)),
                ("is_sample", models.BooleanField(default=False, help_text="True for seeded demo records")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("candidate", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="screenings", to="screening.candidate")),
                ("job", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="screenings", to="screening.job")),
                ("owner", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="screenings", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["-created_at"]},
        ),
    ]
