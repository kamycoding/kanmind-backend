"""Serializers for the auth_app API."""

from typing import ClassVar

from django.contrib.auth import authenticate, get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.authtoken.models import Token

User = get_user_model()
DUPLICATE_EMAIL_MESSAGE = "A user with this email already exists."
INVALID_CREDENTIALS_MESSAGE = "Invalid email or password."


def auth_payload(user, token):
    """Return the response body shared by registration and login."""
    return {
        "token": token.key,
        "fullname": user.fullname,
        "email": user.email,
        "user_id": user.pk,
    }


class UserSerializer(serializers.ModelSerializer):
    """Expose the public fields of a user."""

    class Meta:
        model = User
        fields = ("id", "email", "fullname")


class RegistrationSerializer(serializers.ModelSerializer):
    """Validate registration data and create a user with an auth token."""

    repeated_password = serializers.CharField(
        write_only=True, trim_whitespace=False
    )

    class Meta:
        model = User
        fields = ("fullname", "email", "password", "repeated_password")
        extra_kwargs: ClassVar[dict[str, dict]] = {
            "password": {"write_only": True, "trim_whitespace": False},
            "email": {"validators": []},
        }

    @staticmethod
    def _email_taken(email):
        """Return whether a user already has this email, ignoring case."""
        return User.objects.filter(email__iexact=email).exists()

    def validate_email(self, value):
        """Reject emails that are already registered."""
        if self._email_taken(value):
            raise serializers.ValidationError(DUPLICATE_EMAIL_MESSAGE)
        return value

    def validate(self, attrs):
        """Check the repeated password and Django's password validators."""
        if attrs.pop("repeated_password") != attrs["password"]:
            raise serializers.ValidationError(
                {"repeated_password": "Passwords do not match."}
            )
        candidate = User(email=attrs["email"], fullname=attrs["fullname"])
        try:
            validate_password(attrs["password"], candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages})
        return attrs

    def create(self, validated_data):
        """Create the user and token atomically."""
        try:
            with transaction.atomic():
                user = User.objects.create_user(**validated_data)
                Token.objects.create(user=user)
        except IntegrityError:
            if not self._email_taken(validated_data["email"]):
                raise
            raise serializers.ValidationError(
                {"email": DUPLICATE_EMAIL_MESSAGE}
            )
        return user

    def to_representation(self, instance):
        """Return the registration response payload."""
        return auth_payload(instance, instance.auth_token)


class LoginSerializer(serializers.Serializer):
    """Authenticate an email and password and return the user's token."""

    email = serializers.EmailField()
    password = serializers.CharField(trim_whitespace=False)

    def validate_email(self, value):
        """Lowercase the email, which the field has already stripped."""
        return value.lower()

    def validate(self, attrs):
        """Authenticate the credentials, rejecting inactive users."""
        user = authenticate(self.context.get("request"), **attrs)
        if user is None:
            raise serializers.ValidationError(INVALID_CREDENTIALS_MESSAGE)
        return {"user": user}

    def to_representation(self, instance):
        """Return the login response payload, reusing an existing token."""
        user = instance["user"]
        token, _ = Token.objects.get_or_create(user=user)
        return auth_payload(user, token)
