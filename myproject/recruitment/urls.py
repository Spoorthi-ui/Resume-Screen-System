from django.urls import path
from . import views

urlpatterns = [
    # Public
    path('', views.landing, name='landing'),
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # ATS Module
    path('ats/', views.ats_checker_view, name='ats_checker'),
    path('ats/result/<int:pk>/', views.ats_result_view, name='ats_result'),

    # Jobs
    path('jobs/', views.manage_jobs, name='manage_jobs'),
    path('jobs/create/', views.create_job, name='create_job'),
    path('jobs/<int:pk>/', views.job_detail, name='job_detail'),
    path('jobs/<int:pk>/edit/', views.edit_job, name='edit_job'),
    path('jobs/<int:pk>/delete/', views.delete_job, name='delete_job'),
    path('jobs/<int:pk>/toggle/', views.toggle_job_status, name='toggle_job_status'),
    path('jobs/<int:job_id>/screen/', views.run_ai_screening, name='run_ai_screening'),

    # Candidates
    path('candidates/', views.candidate_list, name='candidate_list'),
    path('candidates/upload/', views.upload_resume, name='upload_resume'),
    path('candidates/shortlisted/', views.shortlisted_candidates, name='shortlisted'),
    path('candidates/<int:pk>/', views.candidate_profile, name='candidate_profile'),
    path('candidates/<int:pk>/edit/', views.edit_candidate, name='edit_candidate'),
    path('candidates/<int:pk>/status/', views.update_candidate_status, name='update_status'),
    path('candidates/<int:pk>/note/', views.add_note, name='add_note'),
    path('candidates/<int:pk>/delete/', views.delete_candidate, name='delete_candidate'),
    path('candidates/<int:pk>/download/', views.download_resume, name='download_resume'),
    path('candidates/<int:pk>/screening/', views.screening_results, name='screening_results'),

    # Interviews
    path('interviews/', views.interview_list, name='interview_list'),
    path('interviews/schedule/', views.schedule_interview, name='schedule_interview'),
    path('interviews/<int:pk>/', views.interview_detail, name='interview_detail'),

    # Reports
    path('reports/', views.reports, name='reports'),
    path('reports/export/', views.export_candidates_csv, name='export_csv'),

    # Profile
    path('profile/', views.profile_view, name='profile'),
    path('profile/password/', views.change_password, name='change_password'),
]
