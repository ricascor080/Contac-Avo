from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("", include("apps.dashboard.urls")),
    path("cuenta/", include("apps.accounts.urls")),
    path("", include("apps.core.urls")),
    path("", include("apps.campo.urls")),
    path("django-admin/", admin.site.urls),
]
