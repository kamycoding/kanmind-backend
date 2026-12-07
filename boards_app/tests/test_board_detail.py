"""Tests for GET, PATCH and DELETE /api/boards/<id>/."""

from django.urls import reverse

from tasks_app.models import Task

from ..models import Board
from .base import BoardTestCase, public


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
