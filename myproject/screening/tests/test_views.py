import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from screening.models import Candidate, Job, Screening

from .helpers import make_docx_bytes, make_pdf_bytes, upload

User = get_user_model()
TEMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEMP_MEDIA, ENABLE_SEMANTIC_AI=False)
class BaseCase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEMP_MEDIA, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("hr1", "hr1@example.com", "StrongPass!234")
        self.other = User.objects.create_user("hr2", "hr2@example.com", "StrongPass!234")
        self.client.login(username="hr1", password="StrongPass!234")

    def screen(self, name="resume.docx", data=None, role="Django Developer", jd="Django and Python developer", job=None):
        data = data if data is not None else make_docx_bytes()
        payload = {"resume": upload(name, data), "job_role": role, "job_description": jd}
        if job:
            payload["job"] = job.pk
        return self.client.post(reverse("screening:screen"), payload)


class AuthTests(BaseCase):
    def test_pages_require_login(self):
        self.client.logout()
        for name in ["dashboard", "screen", "job_list", "candidate_list", "history", "reports"]:
            r = self.client.get(reverse(f"screening:{name}"))
            self.assertEqual(r.status_code, 302, name)
            self.assertIn("/accounts/login/", r["Location"])

    def test_register_creates_user_and_logs_in(self):
        self.client.logout()
        r = self.client.post(reverse("accounts:register"), {
            "username": "newhr", "first_name": "New", "last_name": "HR", "email": "new@example.com",
            "password1": "Sup3r$ecretPass", "password2": "Sup3r$ecretPass"})
        self.assertRedirects(r, reverse("screening:dashboard"))
        self.assertTrue(User.objects.filter(username="newhr").exists())

    def test_register_rejects_duplicate_email(self):
        self.client.logout()
        r = self.client.post(reverse("accounts:register"), {
            "username": "x", "first_name": "A", "last_name": "B", "email": "HR1@example.com",
            "password1": "Sup3r$ecretPass", "password2": "Sup3r$ecretPass"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="x").exists())

    def test_login_and_logout(self):
        self.client.logout()
        r = self.client.post(reverse("accounts:login"), {"username": "hr1", "password": "StrongPass!234"})
        self.assertRedirects(r, reverse("screening:dashboard"))
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get(reverse("screening:dashboard")).status_code, 302)

    def test_bad_login_rejected(self):
        self.client.logout()
        r = self.client.post(reverse("accounts:login"), {"username": "hr1", "password": "wrong"})
        self.assertEqual(r.status_code, 200)

    def test_profile_update(self):
        r = self.client.post(reverse("accounts:profile"), {"first_name": "Hira", "last_name": "R", "email": "hira@example.com"})
        self.assertEqual(r.status_code, 302)
        self.user.refresh_from_db()
        self.assertEqual(self.user.first_name, "Hira")


class UploadTests(BaseCase):
    def test_docx_upload_creates_records(self):
        r = self.screen()
        s = Screening.objects.get()
        self.assertRedirects(r, reverse("screening:result", args=[s.pk]))
        self.assertEqual(s.owner, self.user)
        self.assertEqual(s.candidate.name, "Priya Sharma")
        self.assertEqual(s.candidate.email, "priya.sharma@example.com")
        self.assertTrue(s.resume_file)
        self.assertTrue(0 <= s.ats_score <= 100 and 0 <= s.match_score <= 100)
        self.assertEqual(s.analysis_method, "keyword")

    def test_pdf_upload(self):
        self.screen("r.pdf", make_pdf_bytes())
        self.assertEqual(Screening.objects.count(), 1)

    def test_invalid_uploads_rejected_and_not_saved(self):
        for name, data in [("r.txt", b"hello"), ("r.pdf", b"fake"), ("r.docx", b"PKbroken"), ("r.pdf", b"")]:
            r = self.screen(name, data)
            self.assertEqual(r.status_code, 200, name)
        self.assertEqual(Screening.objects.count(), 0)

    @override_settings(RESUME_MAX_UPLOAD_MB=0)
    def test_oversized_file_rejected(self):
        r = self.screen()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Screening.objects.count(), 0)

    def test_role_required_without_saved_job(self):
        r = self.client.post(reverse("screening:screen"), {"resume": upload("r.docx", make_docx_bytes())})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Screening.objects.count(), 0)

    def test_screening_with_saved_job(self):
        job = Job.objects.create(owner=self.user, title="Backend Dev", description="Django role",
                                 required_skills="Python, Django, Kubernetes", min_experience_years=2)
        r = self.client.post(reverse("screening:screen"), {"resume": upload("r.docx", make_docx_bytes()), "job": job.pk})
        self.assertEqual(r.status_code, 302)
        s = Screening.objects.get()
        self.assertEqual(s.job, job)
        self.assertIn("Kubernetes", s.match_details["required_missing"])

    def test_cannot_use_another_users_job(self):
        job = Job.objects.create(owner=self.other, title="Secret", description="x")
        r = self.client.post(reverse("screening:screen"), {"resume": upload("r.docx", make_docx_bytes()), "job": job.pk})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Screening.objects.count(), 0)

    def test_same_email_reuses_candidate(self):
        self.screen()
        self.screen(role="Python Developer")
        self.assertEqual(Candidate.objects.count(), 1)
        self.assertEqual(Screening.objects.count(), 2)

    def test_result_page_shows_estimate_disclaimer(self):
        self.screen()
        s = Screening.objects.get()
        r = self.client.get(reverse("screening:result", args=[s.pk]))
        self.assertContains(r, "does not guarantee compatibility")
        self.assertContains(r, "Keyword-based")


class PrivacyTests(BaseCase):
    def test_other_user_cannot_access_records(self):
        self.screen()
        s = Screening.objects.get()
        cand = s.candidate
        self.client.logout()
        self.client.login(username="hr2", password="StrongPass!234")
        urls = [
            reverse("screening:result", args=[s.pk]),
            reverse("screening:resume_download", args=[s.pk]),
            reverse("screening:screening_delete", args=[s.pk]),
            reverse("screening:candidate_detail", args=[cand.pk]),
            reverse("screening:candidate_delete", args=[cand.pk]),
        ]
        for u in urls:
            self.assertEqual(self.client.get(u).status_code, 404, u)
        self.assertEqual(self.client.post(urls[2]).status_code, 404)
        self.assertEqual(Screening.objects.count(), 1)
        for name in ["history", "candidate_list"]:
            self.assertNotContains(self.client.get(reverse(f"screening:{name}")), "Priya")
        self.assertNotContains(self.client.get(reverse("screening:export_csv")), "Priya")

    def test_other_user_cannot_edit_job(self):
        job = Job.objects.create(owner=self.other, title="Theirs", description="d")
        self.assertEqual(self.client.get(reverse("screening:job_update", args=[job.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("screening:job_delete", args=[job.pk])).status_code, 404)
        self.assertTrue(Job.objects.filter(pk=job.pk).exists())

    def test_resume_download_works_for_owner(self):
        self.screen()
        s = Screening.objects.get()
        r = self.client.get(reverse("screening:resume_download", args=[s.pk]))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        b"".join(r.streaming_content)


class JobTests(BaseCase):
    def test_job_crud(self):
        r = self.client.post(reverse("screening:job_create"), {
            "title": "Python Dev", "description": "Build things", "required_skills": "Python, SQL",
            "preferred_skills": "Docker", "min_experience_years": 2, "education_required": "B.Tech", "location": "Pune"})
        self.assertEqual(r.status_code, 302)
        job = Job.objects.get()
        self.assertEqual(job.owner, self.user)
        self.assertEqual(job.required_list, ["Python", "SQL"])
        self.client.post(reverse("screening:job_update", args=[job.pk]), {
            "title": "Senior Python Dev", "description": "Build things", "required_skills": "Python",
            "preferred_skills": "", "min_experience_years": 4, "education_required": "", "location": "Pune"})
        job.refresh_from_db()
        self.assertEqual(job.title, "Senior Python Dev")
        self.assertContains(self.client.get(reverse("screening:job_list")), "Senior Python Dev")
        self.client.post(reverse("screening:job_delete", args=[job.pk]))
        self.assertEqual(Job.objects.count(), 0)

    def test_job_validation(self):
        r = self.client.post(reverse("screening:job_create"), {"title": "ab", "description": "", "min_experience_years": 1})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Job.objects.count(), 0)

    def test_deleting_job_keeps_screenings(self):
        job = Job.objects.create(owner=self.user, title="Tmp", description="Django Python")
        self.client.post(reverse("screening:screen"), {"resume": upload("r.docx", make_docx_bytes()), "job": job.pk})
        self.client.post(reverse("screening:job_delete", args=[job.pk]))
        s = Screening.objects.get()
        self.assertIsNone(s.job)
        self.assertEqual(s.job_role, "Tmp")


class CandidateTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.screen()
        self.screen("b.docx", make_docx_bytes("Rahul Das\nrahul@example.com\n\nSkills\nJava, Spring Boot\n\nEducation\nB.Tech\n" + "word " * 60),
                    role="Java Developer", jd="")
        self.priya = Candidate.objects.get(email="priya.sharma@example.com")

    def test_search_filter_sort(self):
        url = reverse("screening:candidate_list")
        self.assertContains(self.client.get(url, {"q": "priya"}), "Priya Sharma")
        self.assertNotContains(self.client.get(url, {"q": "priya"}), "Rahul")
        r = self.client.get(url, {"role": "Java Developer"})
        self.assertContains(r, "Rahul")
        self.assertNotContains(r, "Priya")
        r = self.client.get(url, {"sort": "score_desc"})
        names = [c.name for c in r.context["page"]]
        self.assertEqual(names[0], "Priya Sharma")
        r = self.client.get(url, {"sort": "score_asc"})
        self.assertEqual([c.name for c in r.context["page"]][0], "Rahul Das")

    def test_update_status_and_notes(self):
        url = reverse("screening:candidate_detail", args=[self.priya.pk])
        r = self.client.post(url, {"name": "Priya Sharma", "email": "priya.sharma@example.com", "phone": "",
                                   "status": "shortlisted", "notes": "Strong Django background"})
        self.assertEqual(r.status_code, 302)
        self.priya.refresh_from_db()
        self.assertEqual(self.priya.status, "shortlisted")
        self.assertEqual(self.priya.notes, "Strong Django background")
        self.assertContains(self.client.get(url), "Strong Django background")

    def test_invalid_status_rejected(self):
        url = reverse("screening:candidate_detail", args=[self.priya.pk])
        self.client.post(url, {"name": "x", "email": "", "phone": "", "status": "hired!", "notes": ""})
        self.priya.refresh_from_db()
        self.assertEqual(self.priya.status, "applied")

    def test_delete_candidate_removes_records_and_file(self):
        s = self.priya.screenings.get()
        path = s.resume_file.path
        self.client.post(reverse("screening:candidate_delete", args=[self.priya.pk]))
        self.assertFalse(Candidate.objects.filter(pk=self.priya.pk).exists())
        self.assertFalse(Screening.objects.filter(pk=s.pk).exists())
        import os
        self.assertFalse(os.path.exists(path))


class HistoryReportTests(BaseCase):
    def setUp(self):
        super().setUp()
        self.screen()
        self.screen(role="Java Developer", jd="Java Spring Boot")

    def test_history_filters_and_timestamps(self):
        url = reverse("screening:history")
        r = self.client.get(url)
        self.assertEqual(len(r.context["page"]), 2)
        r = self.client.get(url, {"role": "Java Developer"})
        self.assertEqual(len(r.context["page"]), 1)
        r = self.client.get(url, {"q": "priya"})
        self.assertEqual(len(r.context["page"]), 2)
        self.assertEqual(len(self.client.get(url, {"q": "nobody"}).context["page"]), 0)

    def test_csv_export(self):
        r = self.client.get(reverse("screening:export_csv"), {"role": "Java Developer"})
        self.assertEqual(r["Content-Type"], "text/csv")
        lines = r.content.decode().strip().splitlines()
        self.assertEqual(len(lines), 2)
        self.assertIn("Job match score", lines[0])

    def test_csv_blocks_formula_injection(self):
        from screening.views import _csv_safe
        self.assertEqual(_csv_safe("=1+1"), "'=1+1")
        self.assertEqual(_csv_safe("Normal"), "Normal")

    def test_delete_screening(self):
        s = Screening.objects.first()
        self.client.post(reverse("screening:screening_delete", args=[s.pk]))
        self.assertEqual(Screening.objects.count(), 1)

    def test_dashboard_numbers_come_from_database(self):
        r = self.client.get(reverse("screening:dashboard"))
        self.assertEqual(r.context["total"], 2)
        self.assertEqual(r.context["matching"] + r.context["partial"] + r.context["not_matching"], 2)
        self.assertEqual(r.context["predefined_roles"], 10)

    def test_reports(self):
        r = self.client.get(reverse("screening:reports"))
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.context["total"], 2)
        self.assertEqual(sum(r.context["chart_data"]["ats"]["series"][0]["values"]), 2)

    def test_empty_dashboard_and_reports_render(self):
        self.client.logout()
        self.client.login(username="hr2", password="StrongPass!234")
        self.assertEqual(self.client.get(reverse("screening:dashboard")).status_code, 200)
        self.assertEqual(self.client.get(reverse("screening:reports")).status_code, 200)
