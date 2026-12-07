"""Tests for the project-wide CORS configuration."""

from django.test import override_settings
from django.urls import reverse

from boards_app.tests.base import BoardTestCase

FRONTEND = "http://127.0.0.1:5500"


@override_settings(CORS_ALLOWED_ORIGINS=[FRONTEND, "http://localhost:5500"])
class CorsTests(BoardTestCase):
    """Verify CORS headers for the Live Server frontend origins."""

    def preflight(self, url, origin=FRONTEND, method="PATCH"):
        """Send a browser preflight for an authorized JSON request."""
        return self.client.options(
            url,
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD=method,
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
        )

    def test_preflight_allows_frontend_origin(self):
        board = self.make_board(self.user, [self.user])
        response = self.preflight(reverse("board-detail", args=[board.pk]))
        headers = response.headers
        self.assertEqual(response.status_code, 200)
        self.assertEqual(headers["Access-Control-Allow-Origin"], FRONTEND)
        self.assertIn("authorization", headers["Access-Control-Allow-Headers"])
        for method in ("PATCH", "DELETE"):
            self.assertIn(method, headers["Access-Control-Allow-Methods"])

    def test_preflight_is_answered_without_trailing_slash(self):
        response = self.preflight("/api/boards/1", method="GET")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Access-Control-Allow-Origin"], FRONTEND)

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
