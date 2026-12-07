"""Shared fixtures for the board and task API tests."""

from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tasks_app.models import Task

from ..models import Board

User = get_user_model()
TASK_COUNTERS = ("ticket_count", "tasks_to_do_count", "tasks_high_prio_count")


class BoardTestCase(APITestCase):
    """Create three users, authenticate the first, build boards and tasks."""

    @classmethod
    def setUpTestData(cls):
        cls.user, cls.other, cls.third = (
            User.objects.create_user(f"{name}@mail.de", "pw", fullname=name)
            for name in ("user", "other", "third")
        )

    def setUp(self):
        self.authenticate(self.user)

    def authenticate(self, user):
        """Send the user's token with every following request."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def make_board(self, owner, members=(), title="Board"):
        """Create a board with the given owner and members."""
        board = Board.objects.create(title=title, owner=owner)
        board.members.set(members)
        return board

    def make_task(self, board, **fields):
        """Create a task on the board, overriding the default fields."""
        defaults = {
            "title": "Task",
            "status": Task.Status.TO_DO,
            "priority": Task.Priority.LOW,
            "due_date": "2026-12-07",
        }
        return Task.objects.create(board=board, **{**defaults, **fields})


def public(user):
    """Return the public representation of a user."""
    return {"id": user.pk, "email": user.email, "fullname": user.fullname}
