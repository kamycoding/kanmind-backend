"""API views for the auth_app application."""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework import generics, serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import (
    LoginSerializer,
    RegistrationSerializer,
    UserSerializer,
)

User = get_user_model()


class RegistrationView(generics.CreateAPIView):
    """Register a new user and return an authentication token."""

    serializer_class = RegistrationSerializer
    authentication_classes = []
    permission_classes = [AllowAny]


class LoginView(generics.GenericAPIView):
    """Authenticate a user by email and password and return their token."""

    serializer_class = LoginSerializer
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        """Validate the credentials and return the token payload."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.data)


class EmailCheckView(generics.RetrieveAPIView):
    """Return the user registered with the email in the query string."""

    serializer_class = UserSerializer

    def get_object(self):
        """Find the user by email, ignoring case and outer whitespace."""
        email = self.request.query_params.get("email", "").strip()
        try:
            validate_email(email)
        except DjangoValidationError:
            raise serializers.ValidationError({"email": "Invalid email."})
        return generics.get_object_or_404(User, email__iexact=email)
