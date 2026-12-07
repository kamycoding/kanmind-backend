"""Tests for the Task and Comment admin pages."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from boards_app.models import Board

from ..models import Comment, Task

User = get_user_model()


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
