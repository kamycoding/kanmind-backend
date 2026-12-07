"""Tests for POST /api/tasks/."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from boards_app.models import Board
from boards_app.tests.base import BoardTestCase, public

from ..models import Task

User = get_user_model()


class TaskCreateApiTests(BoardTestCase):
    """Verify POST /api/tasks/."""

    url = reverse("tasks")

    def setUp(self):
        super().setUp()
        self.board = self.make_board(self.other, [self.user, self.third])
        self.payload = {
            "board": self.board.pk,
            "title": "Implement API",
            "description": "Implement the task endpoints",
            "status": "in-progress",
            "priority": "high",
            "assignee_id": self.user.pk,
            "reviewer_id": self.third.pk,
            "due_date": "2026-12-07",
        }

    def post(self, **overrides):
        """Post the task payload with the given fields replaced."""
        data = {**self.payload, **overrides}
        return self.client.post(self.url, data, format="json")

    def test_create_returns_contract_response(self):
        response = self.post()
        expected = {k: v for k, v in self.payload.items() if "_id" not in k}
        expected.update(
            id=Task.objects.get().pk,
            assignee=public(self.user),
            reviewer=public(self.third),
            comments_count=0,
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), expected)

    def test_creator_comes_from_request_user(self):
        self.post(creator=self.third.pk, creator_id=self.third.pk)
        self.assertEqual(Task.objects.get().creator, self.user)

    def test_assignee_reviewer_and_description_are_optional(self):
        optional = ("assignee_id", "reviewer_id", "description")
        omitted = {k: v for k, v in self.payload.items() if k not in optional}
        nulls = {**omitted, "assignee_id": None, "reviewer_id": None}
        for data in (omitted, nulls):
            with self.subTest(data=data):
                response = self.client.post(self.url, data, format="json")
                body = response.json()
                self.assertEqual(response.status_code, 201)
                self.assertEqual(
                    (body["assignee"], body["reviewer"], body["description"]),
                    (None, None, ""),
                )

    def assert_rejected(self, *invalid_overrides):
        """Assert that every override makes the creation fail with 400."""
        for overrides in invalid_overrides:
            with self.subTest(overrides=overrides):
                self.assertEqual(self.post(**overrides).status_code, 400)
        self.assertFalse(Task.objects.exists())

    def test_invalid_fields_are_rejected(self):
        blanks = ("title", "status", "priority", "due_date", "board")
        self.assert_rejected(
            {"status": "unknown"},
            {"priority": "urgent"},
            {"title": "  "},
            {"due_date": "not-a-date"},
            *({field: ""} for field in blanks),
        )

    def test_invalid_assignments_are_rejected(self):
        non_member = self.other.pk
        self.assert_rejected(
            {"assignee_id": 999},
            {"reviewer_id": 999},
            {"assignee_id": non_member},
            {"reviewer_id": non_member},
        )

    def assert_creation_forbidden(self, user):
        """Assert that the user gets 403 and no task is created."""
        self.authenticate(user)
        for overrides in ({}, {"assignee_id": 999}):
            with self.subTest(user=user.email, overrides=overrides):
                self.assertEqual(self.post(**overrides).status_code, 403)
        self.assertFalse(Task.objects.exists())

    def test_owner_who_is_not_a_member_cannot_create_tasks(self):
        self.assert_creation_forbidden(self.other)

    def test_outsider_cannot_create_tasks(self):
        outsider = User.objects.create_user(
            "outsider@mail.de", "pw", fullname="outsider"
        )
        self.assert_creation_forbidden(outsider)

    def test_missing_board_returns_404(self):
        missing = Board.objects.latest("pk").pk + 1
        response = self.post(board=missing, status="unknown")
        self.assertEqual(response.status_code, 404)

    def test_unauthenticated_request_is_rejected(self):
        self.client.credentials()
        self.assertEqual(self.post().status_code, 401)
