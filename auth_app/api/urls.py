"""URL routes for the auth_app API."""

from django.urls import path

from .views import RegistrationView

urlpatterns = [
    path("registration/", RegistrationView.as_view(), name="registration"),
]
