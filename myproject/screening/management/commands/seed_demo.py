"""Create a demo recruiter plus a few clearly-labelled SAMPLE screening records."""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand

from screening import constants as c
from screening.models import Candidate, Job
from screening.services.pipeline import analyze_text, save_screening

SAMPLES = [
    ("Django Developer", "Looking for a Django developer with Python, REST API and PostgreSQL skills.", c.STATUS_SHORTLISTED, """Aarav Mehta
aarav.mehta@example.com | +91 90000 11111

Professional Summary
Backend developer with 3 years of experience building web applications.

Skills
Python, Django, Django REST Framework, PostgreSQL, SQL, Git, Docker, HTML, CSS

Work Experience
Software Developer, Sample Tech  Jan 2021 - Present
- Developed REST APIs for 10000 users using Django
- Improved query performance by 40% with indexing
- Implemented CI/CD with Docker

Education
B.Tech in Computer Science

Projects
- Inventory system built with Django and PostgreSQL

Certifications
- Python for Everybody - Coursera
"""),
    ("Data Analyst", "Data analyst role needing SQL, Excel, Power BI and Python.", c.STATUS_REVIEW, """Neha Kapoor
neha.kapoor@example.com | 9811122233

Summary
Analyst with 2 years of experience in reporting and dashboards.

Skills
SQL, Excel, Power BI, Python, Pandas, Data Visualization

Experience
Data Analyst, Sample Analytics  Mar 2022 - Present
- Built dashboards in Power BI that reduced reporting time by 35%
- Analysed sales data using SQL and Pandas

Education
B.Sc Statistics
"""),
    ("Java Developer", "Java developer with Spring Boot and Hibernate.", c.STATUS_APPLIED, """Rohan Verma
rohan.verma@example.com

Skills
HTML, CSS, JavaScript

Education
Diploma in Computer Engineering
"""),
]


class Command(BaseCommand):
    help = "Create demo user 'demo_hr' (password: DemoPass123!) with sample data labelled as sample."

    def handle(self, *args, **opts):
        User = get_user_model()
        user, created = User.objects.get_or_create(username="demo_hr", defaults={
            "first_name": "Demo", "last_name": "Recruiter", "email": "demo_hr@example.com"})
        if created:
            user.set_password("DemoPass123!")
            user.save()
        if Candidate.objects.filter(owner=user, screenings__is_sample=True).exists():
            self.stdout.write("Sample data already present - nothing to do.")
            return
        Job.objects.get_or_create(owner=user, title="Django Developer (Sample)", defaults={
            "description": "Sample opening for demonstration.", "required_skills": "Python, Django, SQL",
            "preferred_skills": "Docker, PostgreSQL", "min_experience_years": 2,
            "education_required": "B.Tech", "location": "Remote"})
        for role, jd, status, text in SAMPLES:
            parsed, ats_r, match_r = analyze_text(text, role, jd)
            s = save_screening(user, parsed, ats_r, match_r, text, None, role, jd,
                               filename="sample_resume.txt", is_sample=True)
            s.candidate.status = status
            s.candidate.save()
        self.stdout.write(self.style.SUCCESS(
            "Created demo user 'demo_hr' / 'DemoPass123!' with 3 SAMPLE screening records."))
