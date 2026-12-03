"""Tests for the custom User model, its manager and its admin."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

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
