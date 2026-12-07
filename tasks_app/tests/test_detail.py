"""Tests for PATCH and DELETE /api/tasks/<id>/."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from boards_app.tests.base import BoardTestCase, public

from ..models import Task

User = get_user_model()
UPDATE_FIELDS = {
    "title": "New title",
    "description": "New description",
    "status": "review",
    "priority": "high",
    "due_date": "2027-01-15",
}


class TaskDetailApiTests(BoardTestCase):
    """Verify PATCH and DELETE /api/tasks/<id>/."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.outsider = User.objects.create_user(
            "outsider@mail.de", "pw", fullname="outsider"
        )

    def setUp(self):
        super().setUp()
        self.board = self.make_board(self.other, [self.user, self.third])
        self.task = self.make_task(
            self.board,
            creator=self.third,
            assignee=self.user,
            reviewer=self.third,
            description="Old description",
        )
        self.url = reverse("task-detail", args=[self.task.pk])
        self.missing_url = reverse("task-detail", args=[self.task.pk + 1])

    def patch(self, data, url=None):
        """Send a JSON PATCH to the task, or to the given URL."""
        return self.client.patch(url or self.url, data, format="json")

    def snapshot(self):
        """Return the stored task as a dict of its column values."""
        return Task.objects.filter(pk=self.task.pk).values().get()

    def test_patch_returns_contract_response(self):
        assignments = {
            "assignee_id": self.third.pk,
            "reviewer_id": self.user.pk,
        }
        response = self.patch({**UPDATE_FIELDS, **assignments})
        expected = {
            **UPDATE_FIELDS,
            "id": self.task.pk,
            "assignee": public(self.third),
            "reviewer": public(self.user),
        }
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)

    def test_partial_update_preserves_omitted_fields(self):
        before = self.snapshot()
        response = self.patch({"status": "done"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.snapshot(), {**before, "status": "done"})
        self.assertEqual(response.json()["assignee"], public(self.user))

    def test_board_cannot_be_changed(self):
        other_board = self.make_board(self.user, [self.user])
        response = self.patch({"board": other_board.pk, "title": "Moved"})
        self.task.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.task.board, self.board)
        self.assertEqual(self.task.title, "Moved")

    def test_assignments_can_be_cleared(self):
        response = self.patch({"assignee_id": None, "reviewer_id": None})
        self.task.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        body = response.json()
        for role in ("assignee", "reviewer"):
            self.assertIsNone(getattr(self.task, role))
            self.assertIsNone(body[role])

    def assert_unchanged(self, status_code, *payloads, url=None):
        """Assert that every payload gets the status and changes nothing."""
        before = self.snapshot()
        for data in payloads:
            with self.subTest(data=data):
                response = self.patch(data, url)
                self.assertEqual(response.status_code, status_code)
        self.assertEqual(self.snapshot(), before)

    def test_invalid_fields_are_rejected(self):
        self.assert_unchanged(
            400,
            {"status": "unknown"},
            {"priority": "urgent"},
            {"title": "  "},
            {"due_date": "not-a-date"},
            {"assignee_id": 999},
            {"reviewer_id": 999},
            {"assignee_id": self.other.pk},
            {"reviewer_id": self.outsider.pk},
        )

    def test_non_members_cannot_update(self):
        for user in (self.other, self.outsider):
            self.authenticate(user)
            self.assert_unchanged(403, {"title": "x"}, {"status": "unknown"})

    def test_removed_member_assignment_must_be_replaced(self):
        self.board.members.remove(self.third)
        self.assert_unchanged(
            400, {"status": "done"}, {"reviewer_id": self.third.pk}
        )
        for reviewer_id in (None, self.user.pk):
            with self.subTest(reviewer_id=reviewer_id):
                response = self.patch({"reviewer_id": reviewer_id})
                self.assertEqual(response.status_code, 200)

    def test_delete_by_creator_or_board_owner(self):
        for user in (self.third, self.other):
            with self.subTest(user=user.email):
                task = self.make_task(self.board, creator=self.third)
                self.authenticate(user)
                url = reverse("task-detail", args=[task.pk])
                response = self.client.delete(url)
                self.assertEqual(response.status_code, 204)
                self.assertEqual(response.content, b"")
                self.assertFalse(Task.objects.filter(pk=task.pk).exists())

    def test_removed_creator_can_still_delete_task(self):
        self.board.members.remove(self.third)
        self.authenticate(self.third)
        self.assertEqual(self.client.delete(self.url).status_code, 204)

    def test_other_users_cannot_delete(self):
        for user in (self.user, self.outsider):
            with self.subTest(user=user.email):
                self.authenticate(user)
                self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_missing_task_returns_404(self):
        self.assert_unchanged(404, {"title": "x"}, url=self.missing_url)
        response = self.client.delete(self.missing_url)
        self.assertEqual(response.status_code, 404)

    def test_put_is_not_allowed(self):
        response = self.client.put(self.url, {"title": "x"}, format="json")
        self.assertEqual(response.status_code, 405)

    def test_unauthenticated_requests_are_rejected(self):
        self.client.credentials()
        self.assert_unchanged(401, {"title": "x"})
        self.assertEqual(self.client.delete(self.url).status_code, 401)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())
