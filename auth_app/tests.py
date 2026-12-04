"""Tests for the custom User model, its admin and the auth API."""

from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .api.serializers import RegistrationSerializer

User = get_user_model()
PASSWORD = "pw-12345"


class UserModelTests(TestCase):
    """Verify the shape of the email-based User model."""

    def test_email_is_username_field(self):
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(User.REQUIRED_FIELDS, ["fullname"])

    def test_username_field_is_removed(self):
        field_names = [field.name for field in User._meta.get_fields()]
        self.assertNotIn("username", field_names)

    def test_str_returns_email(self):
        user = User(email="ada@example.com", fullname="Ada Lovelace")
        self.assertEqual(str(user), "ada@example.com")


class UserEmailIdentityTests(TestCase):
    """Verify case-insensitive email identity at model and database level."""

    def test_save_normalizes_email(self):
        user = User(email=" Ada@Example.COM ", fullname="Ada")
        user.save()
        self.assertEqual(User.objects.get().email, "ada@example.com")

    def test_save_rejects_blank_email(self):
        with self.assertRaises(ValueError):
            User(email="  ", fullname="Ada").save()

    def test_case_variant_duplicate_is_rejected(self):
        User.objects.create_user("ada@example.com", PASSWORD, fullname="A")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("ADA@Example.com", PASSWORD, fullname="B")

    def test_database_enforces_case_insensitive_uniqueness(self):
        User.objects.create_user("ada@example.com", PASSWORD, fullname="A")
        duplicate = User(email="ADA@example.com", fullname="B")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([duplicate])


class UserManagerTests(TestCase):
    """Verify user and superuser creation."""

    def make_user(self, email):
        """Create a regular user through the manager."""
        return User.objects.create_user(email, PASSWORD, fullname="A")

    def test_create_user_hashes_password(self):
        user = self.make_user("a@example.com")
        self.assertNotEqual(user.password, PASSWORD)
        self.assertTrue(user.check_password(PASSWORD))

    def test_create_user_defaults_to_regular_user(self):
        user = self.make_user("a@example.com")
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_create_user_strips_and_lowercases_email(self):
        user = self.make_user("  Ada.L@EXAMPLE.Com ")
        self.assertEqual(user.email, "ada.l@example.com")

    def test_create_superuser_normalizes_email(self):
        user = User.objects.create_superuser(" Root@Example.COM ", PASSWORD)
        self.assertEqual(user.email, "root@example.com")

    def test_create_user_rejects_empty_or_blank_email(self):
        for email in ("", "   ", None):
            with self.subTest(email=email), self.assertRaises(ValueError):
                self.make_user(email)

    def test_create_user_without_password_is_unusable(self):
        user = User.objects.create_user("a@example.com", fullname="A")
        self.assertFalse(user.has_usable_password())

    def test_create_superuser_sets_flags(self):
        user = User.objects.create_superuser("root@example.com", PASSWORD)
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)

    def test_create_superuser_rejects_false_flags(self):
        for flag in ("is_staff", "is_superuser"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                User.objects.create_superuser(
                    "r@example.com", PASSWORD, **{flag: False}
                )


class UserAdminTests(TestCase):
    """Verify the admin works without a username field."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            "root@example.com", PASSWORD, fullname="Root"
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_changelist_and_change_pages_load(self):
        url = reverse("admin:auth_app_user_changelist")
        self.assertEqual(self.client.get(url).status_code, 200)
        url = reverse("admin:auth_app_user_change", args=[self.admin_user.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_add_form_creates_user_with_hashed_password(self):
        data = {
            "email": "new@example.com",
            "fullname": "New User",
            "password1": "Str0ng-pass-93",
            "password2": "Str0ng-pass-93",
        }
        response = self.client.post(reverse("admin:auth_app_user_add"), data)
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email="new@example.com")
        self.assertNotEqual(user.password, "Str0ng-pass-93")
        self.assertTrue(user.check_password("Str0ng-pass-93"))

    def test_add_form_rejects_case_variant_duplicate(self):
        User.objects.create_user("new@example.com", PASSWORD, fullname="N")
        data = {
            "email": "NEW@example.com",
            "fullname": "Other",
            "password1": "Str0ng-pass-93",
            "password2": "Str0ng-pass-93",
        }
        response = self.client.post(reverse("admin:auth_app_user_add"), data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(User.objects.filter(fullname="Other").count(), 0)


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
        with patch.object(Token.objects, "create", side_effect=IntegrityError):
            with self.assertRaises(IntegrityError):
                self.post()
        self.assertFalse(User.objects.exists())


class LoginApiTests(APITestCase):
    """Verify POST /api/login/."""

    url = reverse("login")
    credentials = {"email": "example@mail.de", "password": "examplePassword"}

    def setUp(self):
        self.user = User.objects.create_user(
            **self.credentials, fullname="Example Username"
        )

    def post(self, **overrides):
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
