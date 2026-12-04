"""Tests for the Task model and the tasks API."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from boards_app.models import Board
from boards_app.tests import BoardTestCase, public

from .models import Task

User = get_user_model()
TASK_FIELDS = {
    "id",
    "board",
    "title",
    "description",
    "status",
    "priority",
    "assignee",
    "reviewer",
    "due_date",
    "comments_count",
}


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


class TaskListApiTests(BoardTestCase):
    """Verify GET /api/tasks/assigned-to-me/ and /api/tasks/reviewing/."""

    def setUp(self):
        super().setUp()
        board = self.make_board(self.other, [self.user, self.third])
        self.assigned = self.make_task(board, assignee=self.user)
        self.reviewing = self.make_task(board, reviewer=self.user)
        self.both = self.make_task(
            board, assignee=self.user, reviewer=self.user
        )
        self.make_task(board, assignee=self.third, reviewer=self.other)

    def ids(self, name):
        """Return the ids listed by the named route."""
        return [task["id"] for task in self.client.get(reverse(name)).json()]

    def test_lists_return_only_matching_tasks(self):
        self.assertEqual(
            self.ids("tasks-assigned"), [self.assigned.pk, self.both.pk]
        )
        self.assertEqual(
            self.ids("tasks-reviewing"), [self.reviewing.pk, self.both.pk]
        )

    def test_list_items_match_contract(self):
        item = self.client.get(reverse("tasks-assigned")).json()[1]
        self.assertEqual(set(item), TASK_FIELDS)
        self.assertEqual(item["assignee"], public(self.user))
        self.assertEqual(item["reviewer"], public(self.user))

    def test_lists_are_empty_without_matching_tasks(self):
        self.authenticate(self.other)
        self.assertEqual(self.ids("tasks-assigned"), [])
        self.authenticate(self.third)
        self.assertEqual(self.ids("tasks-reviewing"), [])

    def test_list_query_count_is_constant(self):
        for name in ("tasks-assigned", "tasks-reviewing"):
            with self.subTest(route=name), self.assertNumQueries(2):
                self.client.get(reverse(name))

    def test_unauthenticated_requests_are_rejected(self):
        self.client.credentials()
        for name in ("tasks-assigned", "tasks-reviewing"):
            with self.subTest(route=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 401)


class TaskAdminTests(TestCase):
    """Verify the Task admin pages."""

    @classmethod
    def setUpTestData(cls):
        cls.admin_user = User.objects.create_superuser(
            "root@example.com", "pw", fullname="Root"
        )
        board = Board.objects.create(title="Board", owner=cls.admin_user)
        cls.task = Task.objects.create(
            board=board,
            creator=cls.admin_user,
            title="Task",
            status=Task.Status.TO_DO,
            priority=Task.Priority.LOW,
            due_date="2026-12-07",
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_changelist_and_change_pages_load(self):
        url = reverse("admin:tasks_app_task_changelist")
        self.assertEqual(self.client.get(url).status_code, 200)
        url = reverse("admin:tasks_app_task_change", args=[self.task.pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_add_form_creates_task(self):
        data = {
            "board": self.task.board_id,
            "creator": self.admin_user.pk,
            "title": "Added in admin",
            "status": Task.Status.TO_DO,
            "priority": Task.Priority.LOW,
            "due_date": "2026-12-07",
        }
        response = self.client.post(reverse("admin:tasks_app_task_add"), data)
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Task.objects.filter(title="Added in admin").exists())
