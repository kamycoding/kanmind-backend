"""Tests for the Board model and the boards API."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tasks_app.models import Task

from .models import Board

User = get_user_model()
TASK_COUNTERS = ("ticket_count", "tasks_to_do_count", "tasks_high_prio_count")
BOARD_FIELDS = {"id", "title", "member_count", "owner_id", *TASK_COUNTERS}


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


class BoardApiTests(BoardTestCase):
    """Verify GET and POST /api/boards/."""

    url = reverse("boards")

    def test_create_returns_contract_response(self):
        data = {"title": "Project Board", "members": [self.user.pk]}
        response = self.client.post(self.url, data)
        expected = {
            "id": Board.objects.get().pk,
            "title": "Project Board",
            "member_count": 1,
            "owner_id": self.user.pk,
            **dict.fromkeys(TASK_COUNTERS, 0),
        }
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json(), expected)

    def test_owner_comes_from_request_user_and_is_not_a_member(self):
        data = {"title": "B", "members": [self.other.pk]}
        data.update(owner=self.other.pk, owner_id=self.other.pk)
        response = self.client.post(self.url, data)
        board = Board.objects.get()
        self.assertEqual(response.json()["owner_id"], self.user.pk)
        self.assertEqual(board.owner, self.user)
        self.assertEqual(list(board.members.all()), [self.other])

    def test_create_with_duplicate_or_no_members(self):
        duplicates = {"title": "A", "members": [self.other.pk] * 2}
        response = self.client.post(self.url, duplicates)
        self.assertEqual(response.json()["member_count"], 1)
        response = self.client.post(self.url, {"title": "B"})
        self.assertEqual(response.json()["member_count"], 0)

    def test_invalid_input_is_rejected(self):
        invalid_payloads = [
            {"members": []},
            {"title": "   "},
            {"title": "B", "members": [999]},
            {"title": "B", "members": [self.other.pk, 999]},
            {"title": "B", "members": ["abc"]},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.post(self.url, payload, format="json")
                self.assertEqual(response.status_code, 400)
        self.assertFalse(Board.objects.exists())

    def test_list_returns_only_accessible_boards_once(self):
        owned = self.make_board(self.user, [self.user], "Owned")
        joined = self.make_board(self.other, [self.user, self.third], "Joined")
        self.make_board(self.other, [self.third], "Unrelated")
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [(b["id"], b["member_count"]) for b in response.json()],
            [(owned.pk, 1), (joined.pk, 2)],
        )
        self.assertEqual(set(response.json()[0]), BOARD_FIELDS)

    def test_list_counters_ignore_member_and_task_multiplication(self):
        board = self.make_board(self.user, [self.other, self.third])
        self.make_task(board, priority="high")
        self.make_task(board, priority="high", status="done")
        self.make_task(board, status="review")
        self.make_task(board)
        self.make_board(self.user, [self.other])
        counts = [
            (b["member_count"], b["ticket_count"], b["tasks_to_do_count"],
             b["tasks_high_prio_count"])
            for b in self.client.get(self.url).json()
        ]
        self.assertEqual(counts, [(2, 4, 2, 2), (1, 0, 0, 0)])

    def test_list_query_count_is_constant(self):
        self.make_board(self.user, [self.other])
        with self.assertNumQueries(2):
            self.client.get(self.url)
        for _ in range(3):
            self.make_board(self.user, [self.other, self.third])
        with self.assertNumQueries(2):
            self.client.get(self.url)

    def test_list_is_empty_without_accessible_boards(self):
        self.make_board(self.other, [self.third])
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_unauthenticated_requests_are_rejected(self):
        self.client.credentials()
        for method in (self.client.get, self.client.post):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(self.url).status_code, 401)

    def test_invalid_token_is_rejected(self):
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.client.get(self.url).status_code, 401)


def nested_task(task_id, **overrides):
    """Return the nested task contract of a default task."""
    return {
        "id": task_id,
        "title": "Task",
        "description": "",
        "status": "to-do",
        "priority": "low",
        "assignee": None,
        "reviewer": None,
        "due_date": "2026-12-07",
        "comments_count": 0,
        **overrides,
    }


def public(user):
    """Return the public representation of a user."""
    return {"id": user.pk, "email": user.email, "fullname": user.fullname}


class BoardDetailApiTests(BoardTestCase):
    """Verify GET, PATCH and DELETE /api/boards/<id>/."""

    def setUp(self):
        super().setUp()
        self.board = self.make_board(self.user, [self.other], "Project")
        self.url = reverse("board-detail", args=[self.board.pk])
        self.missing_url = reverse("board-detail", args=[self.board.pk + 1])

    def test_owner_and_member_can_retrieve_board(self):
        for user in (self.user, self.other):
            self.authenticate(user)
            with self.subTest(user=user.email):
                self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_retrieve_returns_contract_response(self):
        task = self.make_task(self.board, assignee=self.other)
        expected_task = nested_task(task.pk, assignee=public(self.other))
        self.assertEqual(
            self.client.get(self.url).json(),
            {
                "id": self.board.pk,
                "title": "Project",
                "owner_id": self.user.pk,
                "members": [public(self.other)],
                "tasks": [expected_task],
            },
        )

    def test_retrieve_excludes_tasks_of_other_boards(self):
        own = self.make_task(self.board)
        other_board = self.make_board(self.user, [self.other], "Other")
        self.make_task(other_board, title="Elsewhere")
        tasks = self.client.get(self.url).json()["tasks"]
        self.assertEqual([task["id"] for task in tasks], [own.pk])

    def test_retrieve_query_count_is_constant(self):
        self.board.members.add(self.third)
        roles = {"assignee": self.other, "reviewer": self.third}
        for _ in range(3):
            self.make_task(self.board, **roles)
        with self.assertNumQueries(4):
            self.client.get(self.url)

    def test_outsider_is_denied(self):
        self.authenticate(self.third)
        for method in (self.client.get, self.client.patch, self.client.delete):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(self.url).status_code, 403)
        self.assertEqual(Board.objects.get().title, "Project")

    def test_missing_board_returns_404(self):
        for method in (self.client.get, self.client.patch, self.client.delete):
            with self.subTest(method=method.__name__):
                self.assertEqual(method(self.missing_url).status_code, 404)

    def test_unauthenticated_requests_are_rejected(self):
        self.client.credentials()
        for url in (self.url, self.missing_url):
            for method in (
                self.client.get,
                self.client.patch,
                self.client.delete,
            ):
                with self.subTest(url=url, method=method.__name__):
                    self.assertEqual(method(url).status_code, 401)
        self.assertTrue(Board.objects.exists())

    def test_partial_update_keeps_members(self):
        response = self.client.patch(self.url, {"title": "Updated Board"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {
                "id": self.board.pk,
                "title": "Updated Board",
                "owner_data": public(self.user),
                "members_data": [public(self.other)],
            },
        )

    def test_member_replaces_members_but_not_owner(self):
        self.authenticate(self.other)
        data = {"members": [self.third.pk], "owner": self.other.pk}
        data["owner_id"] = self.other.pk
        response = self.client.patch(self.url, data)
        self.board.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["members_data"], [public(self.third)])
        self.assertEqual(self.board.owner, self.user)
        self.assertEqual(list(self.board.members.all()), [self.third])

    def test_invalid_update_changes_nothing(self):
        invalid_payloads = [
            {"title": "   "},
            {"title": "New", "members": [999]},
            {"title": "New", "members": [self.third.pk, "abc"]},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload):
                response = self.client.patch(self.url, payload, format="json")
                self.assertEqual(response.status_code, 400)
        self.board.refresh_from_db()
        self.assertEqual(self.board.title, "Project")
        self.assertEqual(list(self.board.members.all()), [self.other])

    def test_only_owner_can_delete_and_tasks_are_cascaded(self):
        self.make_task(self.board)
        self.authenticate(self.other)
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertTrue(Board.objects.exists())
        self.authenticate(self.user)
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertFalse(Board.objects.exists())
        self.assertFalse(Task.objects.exists())

    def test_put_is_not_allowed(self):
        self.assertEqual(self.client.put(self.url, {}).status_code, 405)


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
