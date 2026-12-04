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

    def test_creation_not_enabled(self):
        """This step exposes GET only."""
        self.authenticate()
        self.assertEqual(self.client.post("/api/boards/", {}).status_code, 405)
