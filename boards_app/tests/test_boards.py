"""Tests for GET and POST /api/boards/."""

from django.urls import reverse

from ..models import Board
from .base import TASK_COUNTERS, BoardTestCase

BOARD_FIELDS = {"id", "title", "member_count", "owner_id", *TASK_COUNTERS}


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
        counters = ("member_count", *TASK_COUNTERS)
        counts = [
            tuple(board[key] for key in counters)
            for board in self.client.get(self.url).json()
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
