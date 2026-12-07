"""Tests for POST /api/registration/."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from ..api.serializers import RegistrationSerializer

User = get_user_model()


class RegistrationApiTests(APITestCase):
    """Verify POST /api/registration/."""

    url = reverse("registration")
    payload = {
        "fullname": "Example Username",
        "email": "example@mail.de",
        "password": "examplePassword",
        "repeated_password": "examplePassword",
    }

    def post(self, **overrides):
        """Post the registration payload with the given fields replaced."""
        return self.client.post(self.url, {**self.payload, **overrides})

    def test_registration_returns_contract_response(self):
        response = self.post()
        user = User.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json(),
            {
                "token": Token.objects.get(user=user).key,
                "fullname": "Example Username",
                "email": "example@mail.de",
                "user_id": user.pk,
            },
        )

    def test_registration_hashes_password(self):
        self.post()
        user = User.objects.get()
        self.assertNotEqual(user.password, self.payload["password"])
        self.assertTrue(user.check_password(self.payload["password"]))

    def test_registration_preserves_password_whitespace(self):
        password = " examplePassword "
        self.post(password=password, repeated_password=password)
        self.assertTrue(User.objects.get().check_password(password))

    def test_registration_normalizes_email(self):
        response = self.post(email=" Example@Mail.DE ")
        self.assertEqual(response.json()["email"], "example@mail.de")

    def test_registration_ignores_invalid_credentials_header(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.post().status_code, 201)

    def test_mismatched_passwords_are_rejected(self):
        response = self.post(repeated_password="otherPassword")
        self.assertEqual(response.status_code, 400)
        self.assertIn("repeated_password", response.json())
        self.assertFalse(User.objects.exists())

    def test_invalid_input_is_rejected(self):
        invalid_overrides = [
            {"fullname": ""},
            {"fullname": "   "},
            {"email": "not-an-email"},
            {"password": "short1", "repeated_password": "short1"},
            {"password": "password", "repeated_password": "password"},
        ]
        for overrides in invalid_overrides:
            with self.subTest(overrides=overrides):
                self.assertEqual(self.post(**overrides).status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_missing_fields_are_rejected(self):
        for field in self.payload:
            data = {k: v for k, v in self.payload.items() if k != field}
            with self.subTest(field=field):
                response = self.client.post(self.url, data)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json())

    def test_case_variant_duplicate_email_is_rejected(self):
        self.post()
        response = self.post(email="EXAMPLE@mail.de")
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())
        self.assertEqual(User.objects.count(), 1)

    def test_duplicate_email_race_returns_400(self):
        self.post()
        with patch.object(
            RegistrationSerializer, "validate_email", lambda self, value: value
        ):
            response = self.post()
        self.assertEqual(response.status_code, 400)
        self.assertIn("email", response.json())

    def test_unrelated_integrity_error_is_not_reported_as_duplicate(self):
        with (
            patch.object(Token.objects, "create", side_effect=IntegrityError),
            self.assertRaises(IntegrityError),
        ):
            self.post()
        self.assertFalse(User.objects.exists())
