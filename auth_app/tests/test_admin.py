"""Tests for the User admin pages."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from . import PASSWORD

User = get_user_model()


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
