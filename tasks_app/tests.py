from django.contrib.auth import get_user_model
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from kanban_app.models import Board
from .models import Task


class AssignedTaskListTests(APITestCase):
    """Verify personal task filtering and the documented response."""

    def setUp(self):
        """Prepare authenticated users and a board."""
        users = get_user_model().objects
        self.user = users.create_user(email="assigned@example.com")
        self.other = users.create_user(email="reviewer@example.com")
        self.board = Board.objects.create(title="Board", owner=self.user)
        self.board.members.add(self.user, self.other)
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.url = "/api/tasks/assigned-to-me/"

    def task(self, **changes):
        """Create a task with explicit test assignments."""
        data = dict(board=self.board, title="Assigned task", description="Work",
                    status="to-do", priority="high", due_date="2026-12-20")
        return Task.objects.create(**(data | changes))

    def test_only_assigned_tasks_are_returned(self):
        """Exclude reviewer-only, other-assignee and unassigned tasks."""
        assigned = self.task(assignee=self.user, reviewer=self.other)
        self.task(assignee=self.other, reviewer=self.user)
        self.task(reviewer=self.user)
        self.task()
        response = self.client.get(self.url, {"assignee_id": self.other.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([task["id"] for task in response.data], [assigned.pk])

    def test_response_fields(self):
        """Return expanded assignments and all documented task fields."""
        task = self.task(assignee=self.user, reviewer=self.other)
        data = self.client.get(self.url).data[0]
        self.assertEqual(set(data), {"id", "board", "title", "description",
                         "status", "priority", "assignee", "reviewer",
                         "due_date", "comments_count"})
        self.assertEqual(data["board"], task.board_id)
        self.assertEqual(data["assignee"]["email"], self.user.email)
        self.assertEqual(set(data["reviewer"]), {"id", "email", "fullname"})
        self.assertEqual(data["reviewer"]["id"], self.other.pk)
        self.assertEqual(data["due_date"], "2026-12-20")
        self.assertEqual(data["comments_count"], 0)

    def test_null_reviewer(self):
        """Keep an optional reviewer empty in the response."""
        self.task(assignee=self.user)
        self.assertIsNone(self.client.get(self.url).data[0]["reviewer"])

    def test_empty_list(self):
        """Return an empty array when no tasks are assigned."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_authentication(self):
        """Reject absent and invalid tokens."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_post_not_allowed(self):
        """Keep the personal list read-only."""
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)


class ReviewingTaskListTests(APITestCase):
    """Verify reviewer filtering, representation and authentication."""

    def setUp(self):
        """Prepare two users and authenticate the reviewer."""
        users = get_user_model().objects
        self.user = users.create_user(email="reviewing@example.com")
        self.other = users.create_user(email="other-reviewer@example.com")
        self.board = Board.objects.create(title="Review board", owner=self.other)
        self.board.members.add(self.user, self.other)
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.url = "/api/tasks/reviewing/"

    def task(self, **changes):
        """Create a task with explicit review assignments."""
        data = dict(board=self.board, title="Review task", description="Work",
                    status="to-do", priority="high", due_date="2026-12-20")
        return Task.objects.create(**(data | changes))

    def test_only_reviewing_tasks_are_returned_across_statuses(self):
        """Include every status while excluding other review assignments."""
        expected = [self.task(reviewer=self.user, status=status).pk
                    for status in ("to-do", "in-progress", "review", "done")]
        self.task(assignee=self.user, reviewer=self.other)
        self.task(assignee=self.user)
        self.task()
        response = self.client.get(self.url, {"reviewer_id": self.other.pk})
        self.assertEqual(response.status_code, 200)
        self.assertEqual([task["id"] for task in response.data], expected)

    def test_response_fields(self):
        """Return the documented fields with expanded user information."""
        task = self.task(assignee=self.other, reviewer=self.user)
        data = self.client.get(self.url).data[0]
        self.assertEqual(set(data), {"id", "board", "title", "description",
                         "status", "priority", "assignee", "reviewer",
                         "due_date", "comments_count"})
        self.assertEqual(data["board"], task.board_id)
        self.assertEqual(data["assignee"]["id"], self.other.pk)
        self.assertEqual(data["reviewer"], {"id": self.user.pk,
                         "email": self.user.email, "fullname": self.user.fullname})
        self.assertEqual(data["due_date"], "2026-12-20")
        self.assertEqual(data["comments_count"], 0)

    def test_null_assignee(self):
        """Return review tasks without requiring an assignee."""
        self.task(reviewer=self.user)
        self.assertIsNone(self.client.get(self.url).data[0]["assignee"])

    def test_empty_list(self):
        """Return an empty array when the user has no reviews."""
        self.task(reviewer=self.other)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_authentication(self):
        """Reject absent and invalid tokens."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_post_not_allowed(self):
        """Keep the reviewer list read-only."""
        self.assertEqual(self.client.post(self.url, {}).status_code, 405)


class TaskCreateTests(APITestCase):
    """Verify creation, assignments, validation and access control."""

    def setUp(self):
        """Prepare two members and an owner without membership."""
        users = get_user_model().objects
        self.user = users.create_user(email="member@example.com", password="test")
        self.other = users.create_user(email="other@example.com", password="test")
        self.owner = users.create_user(email="owner@example.com", password="test")
        self.board = Board.objects.create(title="Board", owner=self.owner)
        self.board.members.add(self.user, self.other)
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.data = dict(board=self.board.pk, title="Task", description="Review",
                         status="review", priority="medium", due_date="2026-12-20")

    def post(self, **changes):
        """Post a variation of valid task input."""
        return self.client.post("/api/tasks/", self.data | changes, format="json")

    def test_create_with_assignments(self):
        """Return expanded users and persist their relations."""
        response = self.post(assignee_id=self.user.pk, reviewer_id=self.other.pk)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["board"], self.board.pk)
        self.assertEqual(response.data["assignee"]["id"], self.user.pk)
        self.assertEqual(response.data["reviewer"]["id"], self.other.pk)
        self.assertEqual(response.data["comments_count"], 0)
        self.assertNotIn("assignee_id", response.data)
        self.assertEqual(Task.objects.get().reviewer, self.other)

    def test_optional_assignments(self):
        """Omitted and explicit null assignments remain empty."""
        for extra in ({}, {"assignee_id": None, "reviewer_id": None}):
            response = self.post(**extra)
            self.assertEqual(response.status_code, 201)
            self.assertIsNone(response.data["assignee"])
            self.assertIsNone(response.data["reviewer"])

    def test_invalid_assignments(self):
        """Reject nonmembers and nonexistent users without creating tasks."""
        for field in ("assignee_id", "reviewer_id"):
            for value in (self.owner.pk, 999999):
                response = self.post(**{field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.assertFalse(Task.objects.exists())

    def test_invalid_fields(self):
        """Reject invalid choices, dates and empty titles."""
        for field, value in (("status", "invalid"), ("priority", "urgent"),
                             ("due_date", "bad"), ("title", "")):
            response = self.post(**{field: value})
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.data)
        self.assertFalse(Task.objects.exists())

    def test_missing_fields(self):
        """Require the documented task input fields."""
        response = self.client.post("/api/tasks/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("board", response.data)
        self.assertIn("title", response.data)

    def test_missing_board(self):
        """Return 404 for nonexistent boards."""
        self.assertEqual(self.post(board=999999).status_code, 404)
        self.assertFalse(Task.objects.exists())

    def test_nonmember_owner_forbidden(self):
        """Ownership alone does not grant task creation membership."""
        token = Token.objects.create(user=self.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.post().status_code, 403)
        self.assertFalse(Task.objects.exists())

    def test_authentication(self):
        """Require a valid token before handling input."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.post().status_code, 401)
        self.assertFalse(Task.objects.exists())

    def test_get_not_allowed(self):
        """Only creation is enabled at this stage."""
        self.assertEqual(self.client.get("/api/tasks/").status_code, 405)

    def test_board_integration_and_cascade(self):
        """Expose created tasks and remove them when their board is deleted."""
        response = self.post(status="to-do", priority="high")
        self.assertEqual(response.status_code, 201)
        detail = self.client.get(f"/api/boards/{self.board.pk}/")
        self.assertEqual(detail.data["tasks"][0]["id"], response.data["id"])
        overview = self.client.get("/api/boards/").data[0]
        for field in ("ticket_count", "tasks_to_do_count", "tasks_high_prio_count"):
            self.assertEqual(overview[field], 1)
        token = Token.objects.create(user=self.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.client.delete(f"/api/boards/{self.board.pk}/").status_code, 204)
        self.assertFalse(Task.objects.exists())
