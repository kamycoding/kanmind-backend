"""Central URL routing: the admin site and the API of every app."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("auth_app.api.urls")),
    path("api/", include("boards_app.api.urls")),
    path("api/", include("tasks_app.api.urls")),
]
