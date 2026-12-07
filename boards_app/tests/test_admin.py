"""Tests for the Board admin pages."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from ..models import Board

User = get_user_model()


class BoardAdminTests(TestCase):
    """Verify the Board admin pages."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            "root@example.com", "pw", fullname="Root"
        )
        cls.board = Board.objects.create(title="Board", owner=cls.admin_user)

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_changelist_and_change_pages_load(self):
        url = reverse("admin:boards_app_board_changelist")
        self.assertEqual(self.client.get(url).status_code, 200)
        url = reverse("admin:boards_app_board_change", args=[self.board.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_add_form_creates_board_with_members(self):
        data = {
            "title": "Added in admin",
            "owner": self.admin_user.pk,
            "members": [self.admin_user.pk],
        }
        url = reverse("admin:boards_app_board_add")
        response = self.client.post(url, data)
        board = Board.objects.get(title="Added in admin")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(list(board.members.all()), [self.admin_user])
