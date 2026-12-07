"""Tests for the Task model and the tasks API."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from boards_app.models import Board
from boards_app.tests import BoardTestCase, public

from .models import Comment, Task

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
UPDATE_FIELDS = {
    "title": "New title",
    "description": "New description",
    "status": "review",
    "priority": "high",
    "due_date": "2027-01-15",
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


class CommentApiTests(BoardTestCase):
    """Verify the comment endpoints below /api/tasks/<id>/comments/."""

    def setUp(self):
        super().setUp()
        self.board = self.make_board(self.other, [self.user, self.third])
        self.task = self.make_task(
            self.board, assignee=self.user, reviewer=self.user
        )
        self.url = reverse("task-comments", args=[self.task.pk])

    def comment(self, author, task=None, content="Comment"):
        """Create a comment by the author on the task."""
        return Comment.objects.create(
            task=task or self.task, author=author, content=content
        )

    def detail_url(self, comment, task=None):
        task_id = (task or self.task).pk
        return reverse("task-comment-detail", args=[task_id, comment.pk])

    def post(self, data):
        return self.client.post(self.url, data, format="json")

    def test_create_returns_contract_response(self):
        response = self.post({"content": "Looks good"})
        comment = Comment.objects.get()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            response.json(),
            {
                "id": comment.pk,
                "created_at": response.json()["created_at"],
                "author": self.user.fullname,
                "content": "Looks good",
            },
        )
        self.assertIsNotNone(comment.created_at)

    def test_author_and_task_come_from_request(self):
        other_task = self.make_task(self.board)
        data = {"content": "x", "author": self.third.pk, "task": other_task.pk}
        self.assertEqual(self.post(data).status_code, 201)
        comment = Comment.objects.get()
        self.assertEqual(comment.author, self.user)
        self.assertEqual(comment.task, self.task)

    def test_invalid_content_is_rejected(self):
        invalid = ({}, {"content": ""}, {"content": "  "}, {"content": None})
        for data in invalid:
            with self.subTest(data=data):
                self.assertEqual(self.post(data).status_code, 400)
        self.assertFalse(Comment.objects.exists())

    def test_list_is_chronological_and_task_specific(self):
        first, second = self.comment(self.third), self.comment(self.user)
        self.comment(self.user, self.make_task(self.board))
        Comment.objects.filter(pk=first.pk).update(
            created_at=second.created_at + timedelta(minutes=1)
        )
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [(c["id"], c["author"]) for c in response.json()],
            [(second.pk, self.user.fullname), (first.pk, self.third.fullname)],
        )

    def test_list_query_count_is_constant(self):
        for author in (self.user, self.third, self.user):
            self.comment(author)
        with self.assertNumQueries(4):
            self.client.get(self.url)

    def test_non_members_cannot_read_or_create(self):
        outsider = User.objects.create_user(
            "outsider@mail.de", "pw", fullname="outsider"
        )
        for user in (self.other, outsider):
            self.authenticate(user)
            with self.subTest(user=user.email):
                self.assertEqual(self.client.get(self.url).status_code, 403)
                self.assertEqual(self.post({"content": ""}).status_code, 403)
        self.assertFalse(Comment.objects.exists())

    def test_author_can_delete_comment(self):
        response = self.client.delete(self.detail_url(self.comment(self.user)))
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertFalse(Comment.objects.exists())

    def test_other_users_cannot_delete_comment(self):
        self.board.members.add(self.other)
        url = self.detail_url(self.comment(self.third))
        for user in (self.user, self.other):
            with self.subTest(user=user.email):
                self.authenticate(user)
                self.assertEqual(self.client.delete(url).status_code, 403)
        self.assertTrue(Comment.objects.exists())

    def test_mismatched_task_and_comment_return_404(self):
        comment = self.comment(self.user)
        url = self.detail_url(comment, self.make_task(self.board))
        self.assertEqual(self.client.delete(url).status_code, 404)
        self.assertTrue(Comment.objects.exists())

    def test_missing_resources_return_404(self):
        comment = self.comment(self.user)
        missing = reverse("task-comments", args=[self.task.pk + 1])
        self.assertEqual(self.client.get(missing).status_code, 404)
        response = self.client.post(missing, {"content": ""}, format="json")
        self.assertEqual(response.status_code, 404)
        for args in ([self.task.pk + 1, comment.pk], [self.task.pk, 999]):
            url = reverse("task-comment-detail", args=args)
            with self.subTest(args=args):
                self.assertEqual(self.client.delete(url).status_code, 404)

    def test_unauthenticated_requests_are_rejected(self):
        url = self.detail_url(self.comment(self.user))
        self.client.credentials()
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.post({"content": "x"}).status_code, 401)
        self.assertEqual(self.client.delete(url).status_code, 401)
        self.assertEqual(Comment.objects.count(), 1)

    def test_comments_are_deleted_with_their_task(self):
        self.comment(self.user)
        self.task.delete()
        self.assertFalse(Comment.objects.exists())

    def test_task_responses_report_comment_counts(self):
        self.make_task(self.board, assignee=self.user, reviewer=self.user)
        for author in (self.user, self.third, self.user):
            self.comment(author)
        board_url = reverse("board-detail", args=[self.board.pk])
        responses = {
            "assigned": self.client.get(reverse("tasks-assigned")).json(),
            "reviewing": self.client.get(reverse("tasks-reviewing")).json(),
            "board": self.client.get(board_url).json()["tasks"],
        }
        for name, tasks in responses.items():
            with self.subTest(response=name):
                self.assertEqual([t["comments_count"] for t in tasks], [3, 0])

    def test_board_counters_ignore_comments(self):
        self.task.priority = Task.Priority.HIGH
        self.task.save()
        self.make_task(self.board)
        for author in (self.user, self.third, self.user):
            self.comment(author)
        board = self.client.get(reverse("boards")).json()[0]
        counters = (
            "member_count",
            "ticket_count",
            "tasks_to_do_count",
            "tasks_high_prio_count",
        )
        self.assertEqual([board[key] for key in counters], [2, 2, 2, 1])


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

    def test_comment_pages_load(self):
        comment = Comment.objects.create(
            task=self.task, author=self.admin_user, content="Admin comment"
        )
        url = reverse("admin:tasks_app_comment_changelist")
        self.assertEqual(self.client.get(url).status_code, 200)
        url = reverse("admin:tasks_app_comment_change", args=[comment.pk])
        self.assertContains(self.client.get(url), "Admin comment")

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
