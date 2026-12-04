from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from .models import Board


class BoardListTests(APITestCase):
    """Verify token authentication, visibility and overview responses."""

    def setUp(self):
        """Prepare owners, membership-only boards and an unrelated board."""
        users = get_user_model().objects
        self.user = users.create_user(email="owner@example.com", password="test")
        other = users.create_user(email="other@example.com", password="test")
        self.owned = Board.objects.create(title="Owned", owner=self.user)
        self.shared = Board.objects.create(title="Shared", owner=other)
        self.shared.members.add(self.user)
        self.owned.members.add(self.user, other)
        Board.objects.create(title="Hidden", owner=other)
        self.token = Token.objects.create(user=self.user)

    def authenticate(self):
        """Send the actual token header used by API clients."""
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {self.token.key}")

    def test_requires_token(self):
        """Anonymous requests receive the documented unauthorized status."""
        self.assertEqual(self.client.get("/api/boards/").status_code, 401)

    def test_invalid_token(self):
        """Reject invalid tokens."""
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.client.get("/api/boards/").status_code, 401)

    def test_visibility_and_duplicates(self):
        """Return owned and shared boards once, excluding unrelated boards."""
        self.authenticate()
        response = self.client.get("/api/boards/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual([row["id"] for row in response.data],
                         [self.owned.id, self.shared.id])

    def test_response_fields_and_counts(self):
        """Expose the documented counts without member details."""
        self.authenticate()
        row = self.client.get("/api/boards/").data[0]
        self.assertEqual(row, {
            "id": self.owned.id, "title": "Owned", "member_count": 2,
            "ticket_count": 0, "tasks_to_do_count": 0,
            "tasks_high_prio_count": 0, "owner_id": self.user.id,
        })

    def test_empty_list(self):
        """Users without boards receive an empty JSON list."""
        self.authenticate()
        self.owned.delete()
        self.shared.members.clear()
        self.assertEqual(self.client.get("/api/boards/").data, [])



class BoardCreateTests(APITestCase):
    """Verify board creation and validation through real token headers."""

    def setUp(self):
        """Create two users and authenticate the owner."""
        users = get_user_model().objects
        self.owner = users.create_user(email="creator@example.com", password="test")
        self.member = users.create_user(email="member@example.com", password="test")
        token = Token.objects.create(user=self.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def post_board(self, **overrides):
        """Send a valid request with optional field replacements."""
        data = {"title": "New board", "members": [self.member.id]}
        data.update(overrides)
        return self.client.post("/api/boards/", data, format="json")

    def test_create_response_and_relations(self):
        """Persist membership and return the documented response."""
        response = self.post_board()
        self.assertEqual(response.status_code, 201)
        board = Board.objects.get(pk=response.data["id"])
        self.assertEqual(board.owner, self.owner)
        self.assertEqual(list(board.members.all()), [self.member])
        self.assertEqual(response.data, {
            "id": board.id, "title": "New board", "member_count": 1,
            "ticket_count": 0, "tasks_to_do_count": 0,
            "tasks_high_prio_count": 0, "owner_id": self.owner.id,
        })

    def test_owner_can_be_member(self):
        """Only explicitly selected members count, including the owner."""
        response = self.post_board(members=[self.owner.id, self.member.id])
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["member_count"], 2)

    def test_empty_members(self):
        """Allow a board without additional members."""
        response = self.post_board(members=[])
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["member_count"], 0)

    def test_owner_cannot_be_forged(self):
        """Ignore client-supplied ownership and keep the authenticated owner."""
        response = self.post_board(owner_id=self.member.id, owner=self.member.id)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner_id"], self.owner.id)

    def test_invalid_input_creates_no_board(self):
        """Reject invalid titles and members before persisting anything."""
        for data in ({"title": ""}, {"title": "x" * 256},
                     {"members": [999999]}, {"members": ["invalid"]},
                     {"members": "invalid"}, {"members": None}):
            with self.subTest(data=data):
                self.assertEqual(self.post_board(**data).status_code, 400)
                self.assertFalse(Board.objects.exists())

    def test_missing_title(self):
        """Require a title."""
        response = self.client.post("/api/boards/", {"members": []}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("title", response.data)
        self.assertFalse(Board.objects.exists())

    def test_requires_valid_token(self):
        """Reject anonymous requests and invalid tokens without saving."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.post_board().status_code, 401)
        self.assertFalse(Board.objects.exists())

    def test_created_board_appears_in_list(self):
        """The owner can immediately see the newly created board."""
        created = self.post_board().data
        response = self.client.get("/api/boards/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [created])
