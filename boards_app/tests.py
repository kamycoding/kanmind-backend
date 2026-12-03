"""Tests for the Board model and the boards API."""

from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Board

User = get_user_model()
TASK_COUNTERS = ("ticket_count", "tasks_to_do_count", "tasks_high_prio_count")
BOARD_FIELDS = {"id", "title", "member_count", "owner_id", *TASK_COUNTERS}


class BoardTestCase(APITestCase):
    """Create three users and authenticate the first one."""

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
        self.assertEqual(
            self.client.get(self.url).json(),
            {
                "id": self.board.pk,
                "title": "Project",
                "owner_id": self.user.pk,
                "members": [public(self.other)],
                "tasks": [],
            },
        )

    def test_retrieve_query_count_is_constant(self):
        self.board.members.add(self.third)
        with self.assertNumQueries(3):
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

    def test_only_owner_can_delete(self):
        self.authenticate(self.other)
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertTrue(Board.objects.exists())
        self.authenticate(self.user)
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self.assertFalse(Board.objects.exists())

    def test_put_is_not_allowed(self):
        self.assertEqual(self.client.put(self.url, {}).status_code, 405)
