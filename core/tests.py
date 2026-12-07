"""Project-wide tests: CORS, token authentication and the Django Admin."""

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse

from boards_app.models import Board
from boards_app.tests.base import BoardTestCase
from tasks_app.models import Comment, Task

User = get_user_model()
FRONTEND = "http://127.0.0.1:5500"
PROTECTED_ENDPOINTS = (
    ("get", "boards"),
    ("post", "boards"),
    ("get", "board-detail"),
    ("patch", "board-detail"),
    ("delete", "board-detail"),
    ("get", "email-check"),
    ("post", "tasks"),
    ("get", "tasks-assigned"),
    ("get", "tasks-reviewing"),
    ("patch", "task-detail"),
    ("delete", "task-detail"),
    ("get", "task-comments"),
    ("post", "task-comments"),
    ("delete", "task-comment-detail"),
)


@override_settings(CORS_ALLOWED_ORIGINS=[FRONTEND, "http://localhost:5500"])
class CorsTests(BoardTestCase):
    """Verify CORS headers for the Live Server frontend origins."""

    def preflight(self, url, origin=FRONTEND):
        """Send a browser preflight for an authorized JSON PATCH request."""
        return self.client.options(
            url,
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="PATCH",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
        )

    def test_preflight_allows_frontend_origin(self):
        url = reverse("board-detail", args=[self.make_board(self.user).pk])
        for path in (url, url.rstrip("/")):
            with self.subTest(path=path):
                response = self.preflight(path)
                origin = response["Access-Control-Allow-Origin"]
                headers = response["Access-Control-Allow-Headers"]
                methods = response["Access-Control-Allow-Methods"]
                self.assertEqual(response.status_code, 200)
                self.assertEqual(origin, FRONTEND)
                self.assertIn("authorization", headers)
                for method in ("PATCH", "DELETE"):
                    self.assertIn(method, methods)

    def test_authorized_request_exposes_response_to_frontend(self):
        response = self.client.get(reverse("boards"), HTTP_ORIGIN=FRONTEND)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], FRONTEND)
        self.assertNotIn("Access-Control-Allow-Credentials", response)

    def test_other_origins_are_not_allowed(self):
        for origin in ("http://evil.example", "http://127.0.0.1:3000"):
            with self.subTest(origin=origin):
                response = self.preflight(reverse("boards"), origin)
                self.assertNotIn("Access-Control-Allow-Origin", response)
                response = self.client.get(
                    reverse("boards"), HTTP_ORIGIN=origin
                )
                self.assertNotIn("Access-Control-Allow-Origin", response)


class TokenRequiredTests(BoardTestCase):
    """Verify that every protected endpoint requires a valid token."""

    def setUp(self):
        super().setUp()
        board = self.make_board(self.user, [self.user])
        self.task = self.make_task(board, creator=self.user)
        self.comment = Comment.objects.create(
            task=self.task, author=self.user, content="Comment"
        )
        self.url_args = {
            "board-detail": [board.pk],
            "task-detail": [self.task.pk],
            "task-comments": [self.task.pk],
            "task-comment-detail": [self.task.pk, self.comment.pk],
        }

    def test_missing_or_invalid_token_is_rejected(self):
        for header in ({}, {"HTTP_AUTHORIZATION": "Token invalid"}):
            self.client.credentials(**header)
            for method, route in PROTECTED_ENDPOINTS:
                url = reverse(route, args=self.url_args.get(route, []))
                with self.subTest(header=header, method=method, route=route):
                    response = getattr(self.client, method)(url)
                    self.assertEqual(response.status_code, 401)
        counts = [m.objects.count() for m in (Board, Task, Comment)]
        self.assertEqual(counts, [1, 1, 1])


class AdminTests(BoardTestCase):
    """Verify that every model is registered and usable in the admin."""

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.admin_user = User.objects.create_superuser(
            "root@example.com", "pw", fullname="Root"
        )

    def setUp(self):
        self.client.force_login(self.admin_user)

    def test_changelist_and_change_pages_load(self):
        task = self.make_task(self.make_board(self.admin_user))
        comment = Comment.objects.create(
            task=task, author=self.admin_user, content="Comment"
        )
        for instance in (self.admin_user, task.board, task, comment):
            meta = instance._meta
            prefix = f"admin:{meta.app_label}_{meta.model_name}"
            change_url = reverse(f"{prefix}_change", args=[instance.pk])
            with self.subTest(model=meta.model_name):
                response = self.client.get(reverse(f"{prefix}_changelist"))
                self.assertEqual(response.status_code, 200)
                self.assertEqual(self.client.get(change_url).status_code, 200)

    def test_user_add_form_creates_user_with_hashed_password(self):
        data = {
            "email": "new@example.com",
            "fullname": "New User",
            "password1": "Str0ng-pass-93",
            "password2": "Str0ng-pass-93",
        }
        response = self.client.post(reverse("admin:auth_app_user_add"), data)
        self.assertEqual(response.status_code, 302)
        user = User.objects.get(email="new@example.com")
        self.assertNotEqual(user.password, "Str0ng-pass-93")
        self.assertTrue(user.check_password("Str0ng-pass-93"))
