"""Serializers for the auth_app API."""

from typing import ClassVar

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.authtoken.models import Token

User = get_user_model()
DUPLICATE_EMAIL_MESSAGE = "A user with this email already exists."


class RegistrationSerializer(serializers.ModelSerializer):
    """Validate registration data and create a user with an auth token."""

    repeated_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ("fullname", "email", "password", "repeated_password")
        extra_kwargs: ClassVar[dict[str, dict]] = {
            "password": {"write_only": True},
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
        return {
            "token": instance.auth_token.key,
            "fullname": instance.fullname,
            "email": instance.email,
            "user_id": instance.pk,
        }
