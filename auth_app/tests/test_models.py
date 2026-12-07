"""Tests for the custom User model and its manager."""

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import TestCase

from . import PASSWORD

User = get_user_model()


class UserModelTests(TestCase):
    """Verify the email identity rules and the manager's staff flags."""

    def test_empty_or_blank_email_is_rejected(self):
        for email in ("", "   ", None):
            with self.subTest(email=email), self.assertRaises(ValueError):
                User.objects.create_user(email, PASSWORD, fullname="A")

    def test_database_enforces_case_insensitive_uniqueness(self):
        User.objects.create_user("ada@example.com", PASSWORD, fullname="A")
        duplicate = User(email="ADA@example.com", fullname="B")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.bulk_create([duplicate])

    def test_manager_sets_and_enforces_staff_flags(self):
        user = User.objects.create_user("a@example.com", PASSWORD)
        root = User.objects.create_superuser("root@example.com", PASSWORD)
        self.assertEqual((user.is_staff, user.is_superuser), (False, False))
        self.assertEqual((root.is_staff, root.is_superuser), (True, True))
        for flag in ("is_staff", "is_superuser"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                User.objects.create_superuser(
                    "r@example.com", PASSWORD, **{flag: False}
                )
