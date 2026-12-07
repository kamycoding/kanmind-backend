"""Tests for the comment endpoints below /api/tasks/<id>/comments/."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.urls import reverse
from django.utils.dateparse import parse_datetime

from boards_app.tests.base import TASK_COUNTERS, BoardTestCase

from ..models import Comment, Task

User = get_user_model()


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
        """Return the delete URL of the comment below the task."""
        task_id = (task or self.task).pk
        return reverse("task-comment-detail", args=[task_id, comment.pk])

    def post(self, data):
        """Post the data as JSON to the task's comment list."""
        return self.client.post(self.url, data, format="json")

    def test_create_returns_contract_response(self):
        response = self.post({"content": "Looks good"})
        body, comment = response.json(), Comment.objects.get()
        created_at = parse_datetime(body.pop("created_at"))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(created_at, comment.created_at)
        self.assertEqual(
            body,
            {
                "id": comment.pk,
                "author": self.user.fullname,
                "content": "Looks good",
            },
        )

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
        counters = ("member_count", *TASK_COUNTERS)
        self.assertEqual([board[key] for key in counters], [2, 2, 2, 1])
