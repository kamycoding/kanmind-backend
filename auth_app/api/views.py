"""API views for the auth_app application."""

from rest_framework import generics
from rest_framework.permissions import AllowAny

from .serializers import RegistrationSerializer


class RegistrationView(generics.CreateAPIView):
    """Register a new user and return an authentication token."""

    serializer_class = RegistrationSerializer
    authentication_classes = []
    permission_classes = [AllowAny]
