"""API views for the auth_app application."""

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from rest_framework import generics, serializers
from rest_framework.authtoken.models import Token
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response

from .serializers import (
    LoginSerializer,
    RegistrationSerializer,
    UserSerializer,
    auth_payload,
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

    def post(self, request: Request) -> Response:
        """Validate the credentials and return the user's existing token."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.validated_data["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return Response(auth_payload(user, token))


class EmailCheckView(generics.RetrieveAPIView):
    """Return the user registered with the email in the query string."""

    request: Request
    queryset = User.objects.all()
    serializer_class = UserSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        """Find the user by email, ignoring case and outer whitespace."""
        email = self.request.query_params.get("email", "").strip()
        try:
            validate_email(email)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {"email": "Invalid email."}
            ) from exc
        return generics.get_object_or_404(
            self.get_queryset(), email__iexact=email
        )
