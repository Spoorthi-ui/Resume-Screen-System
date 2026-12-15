from django.urls import path

from . import views

app_name = "screening"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),

    path("jobs/", views.job_list, name="job_list"),
    path("jobs/new/", views.job_create, name="job_create"),
    path("jobs/<int:pk>/edit/", views.job_update, name="job_update"),
    path("jobs/<int:pk>/delete/", views.job_delete, name="job_delete"),

    path("screen/", views.screen, name="screen"),
    path("results/<int:pk>/", views.result, name="result"),
    path("results/<int:pk>/download/", views.resume_download, name="resume_download"),
    path("results/<int:pk>/delete/", views.screening_delete, name="screening_delete"),

    path("candidates/", views.candidate_list, name="candidate_list"),
    path("candidates/<int:pk>/", views.candidate_detail, name="candidate_detail"),
    path("candidates/<int:pk>/delete/", views.candidate_delete, name="candidate_delete"),

    path("history/", views.history, name="history"),
    path("history/export.csv", views.export_csv, name="export_csv"),

    path("reports/", views.reports, name="reports"),
]
