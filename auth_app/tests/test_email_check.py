"""Tests for GET /api/email-check/."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from . import PASSWORD

User = get_user_model()


class EmailCheckApiTests(APITestCase):
    """Verify GET /api/email-check/."""

    url = reverse("email-check")

    def setUp(self):
        self.user = User.objects.create_user(
            "example@mail.de", PASSWORD, fullname="Example Username"
        )
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_lookup_ignores_case_and_returns_public_fields(self):
        response = self.client.get(self.url, {"email": " Example@Mail.DE "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "id": self.user.pk,
                "email": "example@mail.de",
                "fullname": "Example Username",
            },
        )

    def test_missing_empty_or_invalid_email_is_rejected(self):
        for query in ({}, {"email": ""}, {"email": "not-an-email"}):
            with self.subTest(query=query):
                response = self.client.get(self.url, query)
                self.assertEqual(response.status_code, 400)

    def test_unknown_email_returns_404(self):
        response = self.client.get(self.url, {"email": "nobody@mail.de"})
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_request_is_rejected(self):
        self.client.credentials()
        response = self.client.get(self.url, {"email": "example@mail.de"})
        self.assertEqual(response.status_code, 401)
