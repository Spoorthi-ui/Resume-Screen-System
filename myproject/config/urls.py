from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView

handler404 = "screening.views.error_404"
handler500 = "screening.views.error_500"

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path(
        "robots.txt",
        TemplateView.as_view(template_name="robots.txt", content_type="text/plain"),
    ),
    path("", include("screening.urls")),
]
