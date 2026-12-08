from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from tasks_app.models import Comment, Task
from tasks_app.test_helpers import create_task

from .models import Board


class BoardListTests(APITestCase):
    """Verify token authentication, visibility and overview responses."""

    def setUp(self):
        """Prepare owners, membership-only boards and an unrelated board."""
        users = get_user_model().objects
        self.user = users.create_user(
            email="owner@example.com", password="test"
        )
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
        self.assertEqual(
            [row["id"] for row in response.data],
            [self.owned.id, self.shared.id],
        )

    def test_response_fields_and_counts(self):
        """Expose the documented counts without member details."""
        self.authenticate()
        row = self.client.get("/api/boards/").data[0]
        self.assertEqual(row, self._expected_data())

    def test_empty_list(self):
        """Users without boards receive an empty JSON list."""
        self.authenticate()
        self.owned.delete()
        self.shared.members.clear()
        self.assertEqual(self.client.get("/api/boards/").data, [])

    def _expected_data(self):
        """Build the scenario data used by this test."""
        return dict(
            id=self.owned.id,
            title="Owned",
            member_count=2,
            ticket_count=0,
            tasks_to_do_count=0,
            tasks_high_prio_count=0,
            owner_id=self.user.id,
        )


class BoardCreateTests(APITestCase):
    """Verify board creation and validation through real token headers."""

    def setUp(self):
        """Create two users and authenticate the owner."""
        users = get_user_model().objects
        self.owner = users.create_user(
            email="creator@example.com", password="test"
        )
        self.member = users.create_user(
            email="member@example.com", password="test"
        )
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
        self.assertEqual(response.data, self._expected_data(board))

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
        """
        Ignore client-supplied ownership and keep the authenticated
        owner.
        """
        response = self.post_board(
            owner_id=self.member.id, owner=self.member.id
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["owner_id"], self.owner.id)

    def test_invalid_input_creates_no_board(self):
        """Reject invalid titles and members before persisting anything."""
        for data in (
            {"title": ""},
            {"title": "x" * 256},
            {"members": [999999]},
            {"members": ["invalid"]},
            {"members": "invalid"},
            {"members": None},
        ):
            with self.subTest(data=data):
                self.assertEqual(self.post_board(**data).status_code, 400)
                self.assertFalse(Board.objects.exists())

    def test_missing_title(self):
        """Require a title."""
        response = self.client.post(
            "/api/boards/", {"members": []}, format="json"
        )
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

    def _expected_data(self, board):
        """Build the scenario data used by this test."""
        return dict(
            id=board.id,
            title="New board",
            member_count=1,
            ticket_count=0,
            tasks_to_do_count=0,
            tasks_high_prio_count=0,
            owner_id=self.owner.id,
        )


class BoardDetailTests(APITestCase):
    """Verify detail response, membership access and error statuses."""

    def setUp(self):
        """Create a board with an owner and a distinct member."""
        users = get_user_model().objects
        self.owner = users.create_user(email="detail-owner@example.com")
        self.member = users.create_user(email="detail-member@example.com")
        self.outsider = users.create_user(email="outsider@example.com")
        self.board = Board.objects.create(title="Detail", owner=self.owner)
        self.board.members.add(self.member)
        self.url = f"/api/boards/{self.board.pk}/"

    def authenticate(self, user):
        """Authenticate through an actual token header."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_owner_response(self):
        """Owners need not be members and member data excludes credentials."""
        self.authenticate(self.owner)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, self._expected_board_detail())

    def test_member_access(self):
        """Explicit members can retrieve a board they do not own."""
        self.authenticate(self.member)
        self.assertEqual(self.client.get(self.url).status_code, 200)

    def test_outsider_forbidden(self):
        """Existing inaccessible boards return 403 as documented."""
        self.authenticate(self.outsider)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_missing_board(self):
        """An authenticated request for a nonexistent board returns 404."""
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.get("/api/boards/999999/").status_code, 404
        )

    def test_requires_token(self):
        """Anonymous and invalid-token requests return 401."""
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.client.credentials(HTTP_AUTHORIZATION="Token invalid")
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_empty_members(self):
        """An owner can retrieve a board with no members."""
        self.authenticate(self.owner)
        self.board.members.clear()
        self.assertEqual(self.client.get(self.url).data["members"], [])

    def _expected_board_detail(self):
        """Build the scenario data used by this test."""
        return dict(
            id=self.board.pk,
            title="Detail",
            owner_id=self.owner.pk,
            members=[self._expected_member()],
            tasks=[],
        )

    def _expected_member(self):
        """Return the public fields of the board member."""
        return {
            "id": self.member.pk,
            "email": self.member.email,
            "fullname": self.member.fullname,
        }


class BoardUpdateTests(APITestCase):
    """Verify partial updates and membership replacement permissions."""

    def setUp(self):
        """Create a board, its current member and an unrelated user."""
        users = get_user_model().objects
        self.owner = users.create_user(email="patch-owner@example.com")
        self.member = users.create_user(email="patch-member@example.com")
        self.outsider = users.create_user(email="patch-outsider@example.com")
        self.board = Board.objects.create(title="Original", owner=self.owner)
        self.board.members.add(self.member)
        self.url = f"/api/boards/{self.board.pk}/"
        self.authenticate(self.owner)

    def authenticate(self, user):
        """Authenticate with a real token."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def patch(self, **data):
        """Send a partial JSON update."""
        return self.client.patch(self.url, data, format="json")

    def test_title_only_preserves_members(self):
        """Omitted membership remains unchanged."""
        response = self.patch(title="Changed")
        self.assertEqual(response.status_code, 200)
        self.board.refresh_from_db()
        self.assertEqual(self.board.title, "Changed")
        self.assertEqual(list(self.board.members.all()), [self.member])

    def test_replaces_members_and_response(self):
        """Replace membership and expose only documented user fields."""
        response = self.patch(members=[self.owner.pk, self.outsider.pk])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            set(response.data), {"id", "title", "owner_data", "members_data"}
        )
        self.assertEqual(response.data["owner_data"]["id"], self.owner.pk)
        self._assert_replacement_members(response.data)

    def _assert_replacement_members(self, data):
        """Check expanded members and removal of the previous member."""
        for user in [
            data["owner_data"],
            *data["members_data"],
        ]:
            self.assertEqual(set(user), {"id", "email", "fullname"})
        self.assertCountEqual(
            [row["id"] for row in data["members_data"]],
            [self.owner.pk, self.outsider.pk],
        )
        self.assertFalse(self.board.members.filter(pk=self.member.pk).exists())

    def test_member_can_update_and_remove_self(self):
        """Authorize before updating, then enforce the changed membership."""
        self.authenticate(self.member)
        response = self.patch(title="By member", members=[])
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["members_data"], [])
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_invalid_input_leaves_board_unchanged(self):
        """Reject invalid data before title or membership is saved."""
        for data in (
            {"title": ""},
            {"title": "x" * 256},
            {"title": "Changed", "members": [999999]},
            {"members": None},
            {"members": "invalid"},
        ):
            with self.subTest(data=data):
                self.assertEqual(self.patch(**data).status_code, 400)
                self.board.refresh_from_db()
                self.assertEqual(self.board.title, "Original")
                self.assertEqual(list(self.board.members.all()), [self.member])

    def test_outsider_cannot_update(self):
        """Membership and title remain untouched after forbidden updates."""
        self.authenticate(self.outsider)
        self.assertEqual(self.patch(title="Forbidden").status_code, 403)
        self.board.refresh_from_db()
        self.assertEqual(self.board.title, "Original")

    def test_missing_board(self):
        """Return 404 for an unknown board."""
        self.url = "/api/boards/999999/"
        self.assertEqual(self.patch(title="Missing").status_code, 404)

    def test_requires_valid_token(self):
        """Require authentication for partial updates."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.patch(title="Unauthorized").status_code, 401)

    def test_cannot_change_owner_or_tasks(self):
        """Only title and members are writable."""
        response = self.patch(owner_id=self.outsider.pk, tasks=[{"id": 1}])
        self.assertEqual(response.status_code, 200)
        self.board.refresh_from_db()
        self.assertEqual(self.board.owner_id, self.owner.pk)
        self.assertEqual(self.board.title, "Original")

    def test_put_not_enabled(self):
        """Expose partial updates only, as documented."""
        self.assertEqual(self.client.put(self.url, {}).status_code, 405)


class BoardDeleteTests(APITestCase):
    """Verify owner-only deletion without modifying unrelated data."""

    def setUp(self):
        """Prepare ownership, membership and an unrelated board."""
        users = get_user_model().objects
        self.owner = users.create_user(email="delete-owner@example.com")
        self.member = users.create_user(email="delete-member@example.com")
        self.outsider = users.create_user(email="delete-outsider@example.com")
        self.board = Board.objects.create(title="Delete me", owner=self.owner)
        self.board.members.add(self.member)
        self.other = Board.objects.create(title="Keep me", owner=self.owner)
        self.url = f"/api/boards/{self.board.pk}/"

    def authenticate(self, user):
        """Authenticate using a real token header."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_owner_deletes_board(self):
        """Return an empty 204, removing only the targeted board."""
        self.authenticate(self.owner)
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertFalse(Board.objects.filter(pk=self.board.pk).exists())
        self.assertTrue(Board.objects.filter(pk=self.other.pk).exists())
        self.assertEqual(get_user_model().objects.count(), 3)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.delete(self.url).status_code, 404)

    def test_member_and_outsider_cannot_delete(self):
        """Being a member is insufficient for deletion."""
        for user in (self.member, self.outsider):
            with self.subTest(user=user.email):
                self.authenticate(user)
                self.assertEqual(self.client.delete(self.url).status_code, 403)
                self.assertTrue(
                    Board.objects.filter(pk=self.board.pk).exists()
                )

    def test_deletion_cascades_to_tasks_and_comments(self):
        """Remove child data while preserving another board's task/comments."""
        tasks, comments = self._prepare_board_children()
        self._assert_forbidden_board_deletion()
        self.authenticate(self.owner)
        self.assertEqual(self.client.delete(self.url).status_code, 204)
        self._assert_child_deletion(tasks, comments)

    def _prepare_board_children(self):
        """Create comparable task/comment pairs on two distinct boards."""
        tasks = [
            self._create_board_task(board)
            for board in (self.board, self.other)
        ]
        comments = [
            Comment.objects.create(
                task=task, author=self.member, content="Comment"
            )
            for task in tasks
        ]
        return tasks, comments

    def _create_board_task(self, board):
        """Create the child task used by the board cascade scenario."""
        return create_task(
            board=board, creator=self.member, title="Task", priority="medium"
        )

    def _assert_forbidden_board_deletion(self):
        """Forbidden deletion must preserve both boards' children."""
        self.authenticate(self.member)
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertEqual(Task.objects.count(), 2)
        self.assertEqual(Comment.objects.count(), 2)

    def _assert_child_deletion(self, tasks, comments):
        """Only the deleted board's tasks and comments should be gone."""
        self.assertFalse(Task.objects.filter(pk=tasks[0].pk).exists())
        self.assertFalse(Comment.objects.filter(pk=comments[0].pk).exists())
        self.assertTrue(Task.objects.filter(pk=tasks[1].pk).exists())
        self.assertTrue(Comment.objects.filter(pk=comments[1].pk).exists())

    def test_requires_valid_token(self):
        """Anonymous or invalid-token attempts cannot delete a board."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.delete(self.url).status_code, 401)
            self.assertTrue(Board.objects.filter(pk=self.board.pk).exists())

    def test_missing_board(self):
        """Authenticated deletion of an unknown board returns 404."""
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.delete("/api/boards/999999/").status_code, 404
        )


class EmailCheckTests(APITestCase):
    """Verify lookup results, input validation and authentication."""

    def setUp(self):
        """Authenticate a user and prepare another registered email."""
        users = get_user_model().objects
        self.user = users.create_user(
            email="lookup@example.com", fullname="Lookup"
        )
        self.other = users.create_user(
            email="other+tag@example.com", fullname="Other"
        )
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.url = "/api/email-check/"

    def test_existing_user(self):
        """Return public user fields without requiring a shared board."""
        response = self.client.get(self.url, {"email": self.other.email})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.data,
            {
                "id": self.other.pk,
                "email": self.other.email,
                "fullname": "Other",
            },
        )

    def test_own_email(self):
        """A user can look up their own registered address."""
        response = self.client.get(self.url, {"email": self.user.email})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["id"], self.user.pk)

    def test_missing_blank_and_invalid_email(self):
        """Require a nonempty, well-formed email query parameter."""
        for query in ({}, {"email": ""}, {"email": "invalid"}):
            with self.subTest(query=query):
                response = self.client.get(self.url, query)
                self.assertEqual(response.status_code, 400)
                self.assertIn("email", response.data)

    def test_unknown_email(self):
        """A valid but unregistered email returns 404."""
        response = self.client.get(self.url, {"email": "missing@example.com"})
        self.assertEqual(response.status_code, 404)
        self.assertIn("detail", response.data)

    def test_requires_valid_token(self):
        """Reject unauthenticated and invalid-token lookups."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            response = self.client.get(self.url, {"email": self.other.email})
            self.assertEqual(response.status_code, 401)

    def test_post_not_enabled(self):
        """Lookup accepts GET rather than a JSON POST body."""
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)
