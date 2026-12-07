"""Tests for POST /api/login/."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

User = get_user_model()


class LoginApiTests(APITestCase):
    """Verify POST /api/login/."""

    url = reverse("login")
    credentials = {"email": "example@mail.de", "password": "examplePassword"}

    def setUp(self):
        self.user = User.objects.create_user(
            **self.credentials, fullname="Example Username"
        )

    def post(self, **overrides):
        """Post the login credentials with the given fields replaced."""
        return self.client.post(self.url, {**self.credentials, **overrides})

    def test_login_returns_contract_response(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "token": Token.objects.get(user=self.user).key,
                "fullname": "Example Username",
                "email": "example@mail.de",
                "user_id": self.user.pk,
            },
        )

    def test_login_reuses_existing_token(self):
        token = Token.objects.create(user=self.user)
        for _ in range(2):
            self.assertEqual(self.post().json()["token"], token.key)
        self.assertEqual(Token.objects.count(), 1)

    def test_login_ignores_invalid_credentials_header(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.post().status_code, 200)

    def test_invalid_credentials_get_the_same_generic_error(self):
        wrong_password = self.post(password="wrongPassword")
        unknown_email = self.post(email="nobody@mail.de")
        self.assertEqual(wrong_password.status_code, 400)
        self.assertEqual(wrong_password.json(), unknown_email.json())
        self.assertFalse(Token.objects.exists())

    def test_missing_fields_are_rejected(self):
        for field in self.credentials:
            data = {k: v for k, v in self.credentials.items() if k != field}
            with self.subTest(field=field):
                response = self.client.post(self.url, data)
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.json())

    def test_login_normalizes_email(self):
        response = self.post(email=" Example@Mail.DE ")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["email"], "example@mail.de")

    def test_inactive_user_is_rejected(self):
        User.objects.update(is_active=False)
        self.assertEqual(self.post().status_code, 400)
        self.assertFalse(Token.objects.exists())

    def test_password_whitespace_is_preserved(self):
        User.objects.create_user(
            "spaced@mail.de", " spaced pass ", fullname="Spaced"
        )
        credentials = {"email": "spaced@mail.de"}
        for password, status in ((" spaced pass ", 200), ("spaced pass", 400)):
            with self.subTest(password=password):
                response = self.post(password=password, **credentials)
                self.assertEqual(response.status_code, status)
