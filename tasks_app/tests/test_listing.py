"""Tests for GET /api/tasks/assigned-to-me/ and /api/tasks/reviewing/."""

from django.urls import reverse

from boards_app.tests.base import BoardTestCase, public

from ..models import Comment, Task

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

    def test_removed_member_loses_and_regains_task_visibility(self):
        board = self.assigned.board
        board.members.remove(self.user)
        self.assertEqual(self.ids("tasks-assigned"), [])
        self.assertEqual(self.ids("tasks-reviewing"), [])
        self.assertEqual(Task.objects.filter(assignee=self.user).count(), 2)
        board.members.add(self.user)
        self.assertEqual(
            self.ids("tasks-assigned"), [self.assigned.pk, self.both.pk]
        )

    def test_membership_filter_keeps_comment_counts_and_queries(self):
        for author in (self.user, self.third):
            Comment.objects.create(task=self.both, author=author, content="x")
        with self.assertNumQueries(2):
            tasks = self.client.get(reverse("tasks-assigned")).json()
        self.assertEqual([t["comments_count"] for t in tasks], [0, 2])

    def test_unauthenticated_requests_are_rejected(self):
        self.client.credentials()
        for name in ("tasks-assigned", "tasks-reviewing"):
            with self.subTest(route=name):
                response = self.client.get(reverse(name))
                self.assertEqual(response.status_code, 401)
