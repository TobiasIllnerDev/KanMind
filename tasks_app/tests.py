from datetime import timedelta

from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from kanban_app.models import Board
from tasks_app.test_helpers import TASK_RESPONSE_FIELDS, create_task

from .models import Comment, Task


class TaskCommentDeleteTests(APITestCase):
    """Verify author-only deletion and nested task scoping."""

    def setUp(self):
        """Prepare author, owner, member and outsider roles."""
        users = get_user_model().objects
        self.author = users.create_user(email="comment-delete@example.com")
        self.owner = users.create_user(
            email="comment-delete-owner@example.com"
        )
        self.member = users.create_user(
            email="comment-delete-member@example.com"
        )
        self.outsider = users.create_user(
            email="comment-delete-outsider@example.com"
        )
        self._prepare_board_task()

    def _prepare_board_task(self):
        """Verify the scenario result."""
        self.board = Board.objects.create(title="Board", owner=self.owner)
        self.board.members.add(self.author, self.member)
        self.task = create_task(
            board=self.board, creator=self.member, title="Task"
        )
        self._prepare_comments()

    def _prepare_comments(self):
        """Verify the scenario result."""
        self.comment = Comment.objects.create(
            task=self.task, author=self.author, content="Delete"
        )
        self.other = Comment.objects.create(
            task=self.task, author=self.author, content="Keep"
        )
        self.url = f"/api/tasks/{self.task.pk}/comments/{self.comment.pk}/"
        self.authenticate(self.author)

    def authenticate(self, user):
        """Use a token belonging to the selected user."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_author_can_delete(self):
        """Delete only the selected comment and update the comment count."""
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertFalse(Comment.objects.filter(pk=self.comment.pk).exists())
        self.assertTrue(Comment.objects.filter(pk=self.other.pk).exists())
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())
        listed = self.client.get(f"/api/tasks/{self.task.pk}/comments/")
        self.assertEqual([item["id"] for item in listed.data], [self.other.pk])
        board = self.client.get(f"/api/boards/{self.board.pk}/")
        self.assertEqual(board.data["tasks"][0]["comments_count"], 1)
        self.assertEqual(self.client.delete(self.url).status_code, 404)

    def test_author_can_delete_after_leaving_board(self):
        """Author-only deletion does not impose an extra membership rule."""
        self.board.members.remove(self.author)
        self.assertEqual(self.client.delete(self.url).status_code, 204)

    def test_other_roles_forbidden(self):
        """
        Neither ownership, task creation nor membership overrides
        authorship.
        """
        for user in (self.owner, self.member, self.outsider):
            self.authenticate(user)
            self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_authentication(self):
        """Reject absent and invalid tokens without deletion."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.delete(self.url).status_code, 401)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_unknown_task_or_comment(self):
        """Return 404 for either missing parent or missing comment."""
        for task_id, comment_id in (
            (999999, self.comment.pk),
            (self.task.pk, 999999),
        ):
            self.assertEqual(
                self.client.delete(
                    f"/api/tasks/{task_id}/comments/{comment_id}/"
                ).status_code,
                404,
            )

    def test_comment_must_belong_to_url_task(self):
        """Do not delete an existing comment through a different task URL."""
        other_task = create_task(board=self.board, title="Other")
        response = self.client.delete(
            f"/api/tasks/{other_task.pk}/comments/{self.comment.pk}/"
        )
        self.assertEqual(response.status_code, 404)
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_invalid_ids(self):
        """Return 400 for malformed IDs in either URL position."""
        for value in ("abc", "0", "-1", "1.5", "999999999999999999999"):
            for task_id, comment_id in (
                (value, self.comment.pk),
                (self.task.pk, value),
            ):
                self.assertEqual(
                    self.client.delete(
                        f"/api/tasks/{task_id}/comments/{comment_id}/"
                    ).status_code,
                    400,
                )
        self.assertTrue(Comment.objects.filter(pk=self.comment.pk).exists())

    def test_other_methods_not_allowed(self):
        """Keep the comment detail endpoint restricted to deletion."""
        for method in ("get", "post", "put", "patch"):
            self.assertEqual(
                getattr(self.client, method)(self.url).status_code, 405
            )


class TaskCommentListTests(APITestCase):
    """Verify comment representation, ordering and task access."""

    def setUp(self):
        """Prepare a member and a board owner without membership."""
        users = get_user_model().objects
        self.member = users.create_user(
            email="comments@example.com", fullname="Test Member"
        )
        self.owner = users.create_user(
            email="comments-owner@example.com", fullname="Board Owner"
        )
        self._prepare_comment_board(users)

    def _prepare_comment_board(self, users):
        """Verify the scenario result."""
        self.outsider = users.create_user(
            email="comments-outsider@example.com"
        )
        self.board = Board.objects.create(title="Comments", owner=self.owner)
        self.board.members.add(self.member)
        self.task = create_task(board=self.board, title="Task")
        self.url = f"/api/tasks/{self.task.pk}/comments/"
        self.authenticate(self.member)

    def authenticate(self, user):
        """Authenticate the selected user."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def test_representation_filtering_and_chronological_order(self):
        """Order by creation time rather than ID and exclude other tasks."""

        later = Comment.objects.create(
            task=self.task, author=self.member, content="Later"
        )
        self._prepare_earlier_comment(later)

    def _prepare_earlier_comment(self, later):
        """Verify the scenario result."""
        earlier = Comment.objects.create(
            task=self.task, author=self.owner, content="Earlier"
        )
        Comment.objects.filter(pk=earlier.pk).update(
            created_at=timezone.now() - timedelta(days=1)
        )
        self._request_comments_with_other_task(earlier, later)

    def _request_comments_with_other_task(self, earlier, later):
        """Verify the scenario result."""
        other_task = create_task(board=self.board, title="Other")
        Comment.objects.create(
            task=other_task, author=self.member, content="Hidden"
        )
        response = self.client.get(self.url)
        self._assert_comment_order_and_schema(earlier, later, response)

    def _assert_comment_order_and_schema(self, earlier, later, response):
        """Verify the scenario result."""
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [item["id"] for item in response.data], [earlier.pk, later.pk]
        )
        self.assertEqual(
            set(response.data[0]), {"id", "created_at", "author", "content"}
        )
        self._assert_comment_content_and_date(earlier, response)

    def _assert_comment_content_and_date(self, earlier, response):
        """Verify the scenario result."""
        self.assertEqual(response.data[0]["author"], "Board Owner")
        self.assertEqual(response.data[0]["content"], "Earlier")

        earlier.refresh_from_db()
        self.assertEqual(
            parse_datetime(response.data[0]["created_at"]), earlier.created_at
        )

    def test_equal_timestamps_have_stable_order(self):
        """Use comment IDs to break timestamp ties."""
        first = Comment.objects.create(
            task=self.task, author=self.member, content="First"
        )
        second = Comment.objects.create(
            task=self.task, author=self.member, content="Second"
        )
        self._assert_tied_comment_order(first, second)

    def _assert_tied_comment_order(self, first, second):
        """Verify the scenario result."""
        Comment.objects.filter(pk=second.pk).update(
            created_at=first.created_at
        )
        self.assertEqual(
            [item["id"] for item in self.client.get(self.url).data],
            [first.pk, second.pk],
        )

    def test_empty_list(self):
        """Return an unpaginated empty array for a task without comments."""
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_nonmembers_forbidden_even_without_comments(self):
        """Ownership alone does not grant comment access."""
        for user in (self.owner, self.outsider):
            self.authenticate(user)
            self.assertEqual(self.client.get(self.url).status_code, 403)
        self.board.members.remove(self.member)
        self.authenticate(self.member)
        self.assertEqual(self.client.get(self.url).status_code, 403)

    def test_authentication(self):
        """Reject absent and invalid tokens."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_unknown_task(self):
        """Do not confuse an unknown task with a task without comments."""
        self.assertEqual(
            self.client.get("/api/tasks/999999/comments/").status_code, 404
        )

    def test_create_comment_and_list_it(self):
        """
        Return the documented response and persist the authenticated
        author.
        """
        response = self.client.post(
            self.url, {"content": "New comment"}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            set(response.data), {"id", "created_at", "author", "content"}
        )
        self._assert_comment_persisted(response)

    def _assert_comment_persisted(self, response):
        """Verify the scenario result."""
        self.assertEqual(response.data["author"], self.member.fullname)
        self.assertEqual(response.data["content"], "New comment")
        comment = Comment.objects.get(pk=response.data["id"])
        self.assertEqual(comment.author_id, self.member.pk)
        self.assertEqual(comment.task_id, self.task.pk)
        self.assertEqual(self.client.get(self.url).data, [response.data])
        board = self.client.get(f"/api/boards/{self.board.pk}/")
        self.assertEqual(board.data["tasks"][0]["comments_count"], 1)

    def test_create_rejects_empty_content(self):
        """Require content and reject null, empty and whitespace-only input."""
        for data in (
            {},
            {"content": ""},
            {"content": "  \n\t"},
            {"content": None},
        ):
            response = self.client.post(self.url, data, format="json")
            self.assertEqual(response.status_code, 400)
            self.assertIn("content", response.data)
        self.assertFalse(Comment.objects.exists())

    def test_create_cannot_forge_metadata(self):
        """Ignore client author, task, ID and creation time."""
        response = self.client.post(
            self.url,
            self._forged_comment_data(),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        comment = Comment.objects.get(pk=response.data["id"])
        self.assertEqual(comment.author_id, self.member.pk)
        self.assertEqual(comment.task_id, self.task.pk)
        self.assertNotEqual(comment.pk, 999999)
        self.assertNotEqual(comment.created_at.year, 2000)
        self.assertEqual(response.data["author"], self.member.fullname)

    def test_create_requires_membership(self):
        """Reject nonmembers before validating content."""
        for user in (self.owner, self.outsider):
            self.authenticate(user)
            for data in ({}, {"content": "Forbidden"}):
                self.assertEqual(
                    self.client.post(
                        self.url, data, format="json"
                    ).status_code,
                    403,
                )
        self._assert_removed_member_cannot_comment()

    def _assert_removed_member_cannot_comment(self):
        """Verify the scenario result."""
        self.board.members.remove(self.member)
        self.authenticate(self.member)
        self.assertEqual(
            self.client.post(self.url, {"content": "Forbidden"}).status_code,
            403,
        )
        self.assertFalse(Comment.objects.exists())

    def test_create_requires_authentication(self):
        """Reject missing and invalid tokens without creating comments."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(
                self.client.post(self.url, {"content": "Test"}).status_code,
                401,
            )
        self.assertFalse(Comment.objects.exists())

    def test_create_unknown_task(self):
        """Return 404 for nonexistent task IDs before validating content."""
        for data in ({}, {"content": "Test"}):
            response = self.client.post(
                "/api/tasks/999999/comments/", data, format="json"
            )
            self.assertEqual(response.status_code, 404)
        self.assertFalse(Comment.objects.exists())

    def test_counts_and_task_deletion(self):
        """Expose real comment counts and cascade comments with their task."""
        Comment.objects.create(
            task=self.task, author=self.member, content="Test"
        )
        self.task.assignee = self.member
        self.task.save()
        assigned = self.client.get("/api/tasks/assigned-to-me/")
        self._assert_counts_and_cascade(assigned)

    def _assert_counts_and_cascade(self, assigned):
        """Verify the scenario result."""
        self.assertEqual(assigned.data[0]["comments_count"], 1)
        board = self.client.get(f"/api/boards/{self.board.pk}/")
        self.assertEqual(board.data["tasks"][0]["comments_count"], 1)
        self.authenticate(self.owner)
        self.assertEqual(
            self.client.delete(f"/api/tasks/{self.task.pk}/").status_code, 204
        )
        self.assertFalse(Comment.objects.exists())

    def _forged_comment_data(self):
        """Build the scenario data used by this test."""
        return dict(
            content="Real author",
            author="Forged",
            author_id=self.owner.pk,
            task=999999,
            task_id=999999,
            id=999999,
            created_at="2000-01-01T00:00:00Z",
        )


class TaskDeleteTests(APITestCase):
    """Verify deletion is limited to creators and board owners."""

    def setUp(self):
        """Prepare an owner, creator, assigned member and outsider."""
        users = get_user_model().objects
        self.owner = users.create_user(email="delete-owner@example.com")
        self.creator = users.create_user(email="delete-creator@example.com")
        self.member = users.create_user(email="delete-member@example.com")
        self.outsider = users.create_user(email="delete-outsider@example.com")
        self.board = Board.objects.create(
            title="Delete board", owner=self.owner
        )
        self.board.members.add(self.creator, self.member)
        self._prepare_task_to_delete()

    def _prepare_task_to_delete(self):
        """Verify the scenario result."""
        self.task = create_task(
            board=self.board,
            creator=self.creator,
            title="Delete task",
            assignee=self.member,
            reviewer=self.member,
        )
        self.url = f"/api/tasks/{self.task.pk}/"

    def authenticate(self, user):
        """Use a valid token for the selected user."""
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def assert_deleted(self):
        """Return an empty 204 response and remove only the selected task."""
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, 204)
        self.assertEqual(response.content, b"")
        self.assertFalse(Task.objects.filter(pk=self.task.pk).exists())
        self.assertTrue(Board.objects.filter(pk=self.board.pk).exists())

    def test_creator_can_delete_after_leaving_board(self):
        """Creator rights do not require current membership."""
        self.board.members.remove(self.creator)
        self.authenticate(self.creator)
        self.assert_deleted()

    def test_nonmember_board_owner_can_delete(self):
        """Board ownership grants deletion independently of membership."""
        self.authenticate(self.owner)
        self.assert_deleted()

    def test_member_and_outsider_cannot_delete(self):
        """Assignments and membership alone do not grant deletion."""
        for user in (self.member, self.outsider):
            self.authenticate(user)
            self.assertEqual(self.client.delete(self.url).status_code, 403)
            self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_authentication(self):
        """Reject absent and invalid tokens without removing the task."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.client.delete(self.url).status_code, 401)
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_unknown_and_deleted_tasks_return_404(self):
        """Unknown IDs and repeated deletion return not found."""
        self.authenticate(self.creator)
        self.assertEqual(
            self.client.delete("/api/tasks/999999/").status_code, 404
        )
        self.assert_deleted()
        self.assertEqual(self.client.delete(self.url).status_code, 404)

    def test_legacy_task_can_only_be_deleted_by_owner(self):
        """
        Do not invent a creator for tasks created before tracking
        existed.
        """
        self.task.creator = None
        self.task.save()
        self.authenticate(self.creator)
        self.assertEqual(self.client.delete(self.url).status_code, 403)
        self.authenticate(self.owner)
        self.assert_deleted()

    def test_malformed_task_id(self):
        """Return the documented 400 for malformed task IDs."""
        self.authenticate(self.creator)
        for task_id in ("invalid", "-1", "0", "1.5", "999999999999999999999"):
            self.assertEqual(
                self.client.delete(f"/api/tasks/{task_id}/").status_code, 400
            )
        self.assertTrue(Task.objects.filter(pk=self.task.pk).exists())

    def test_creation_records_authenticated_creator(self):
        """Ignore a forged creator field and preserve attribution on PATCH."""
        self.authenticate(self.creator)
        response = self.client.post(
            "/api/tasks/",
            self._forged_task_data(),
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        task = Task.objects.get(pk=response.data["id"])
        self.assertEqual(task.creator_id, self.creator.pk)
        self._try_forged_creator_update(task)

    def _try_forged_creator_update(self, task):
        """Try to change task attribution as another board member."""
        self.authenticate(self.member)
        response = self.client.patch(
            f"/api/tasks/{task.pk}/",
            {
                "title": "Updated",
                "creator": self.member.pk,
                "creator_id": self.member.pk,
            },
            format="json",
        )
        self._assert_creator_unchanged(response, task)

    def _assert_creator_unchanged(self, response, task):
        """Verify the scenario result."""
        self.assertEqual(response.status_code, 200)
        task.refresh_from_db()
        self.assertEqual(task.creator_id, self.creator.pk)
        self.assertEqual(
            self.client.delete(f"/api/tasks/{task.pk}/").status_code, 403
        )

    def _forged_task_data(self):
        """Build the scenario data used by this test."""
        return dict(
            board=self.board.pk,
            title="New",
            description="Work",
            status="to-do",
            priority="low",
            due_date="2026-12-20",
            creator=self.outsider.pk,
            creator_id=self.outsider.pk,
        )


class TaskUpdateTests(APITestCase):
    """Verify partial updates, response fields and board membership."""

    def setUp(self):
        """Prepare members, a nonmember owner and an existing task."""
        users = get_user_model().objects
        self.user = users.create_user(email="update@example.com")
        self.other = users.create_user(email="update-other@example.com")
        self.owner = users.create_user(email="update-owner@example.com")
        self.board = Board.objects.create(title="Board", owner=self.owner)
        self.board.members.add(self.user, self.other)
        self._prepare_update_task()

    def _prepare_update_task(self):
        """Prepare the task and authenticate its board member."""
        self.task = create_task(
            board=self.board,
            title="Original",
            assignee=self.user,
            reviewer=self.other,
        )
        self.url = f"/api/tasks/{self.task.pk}/"
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")

    def patch(self, **data):
        """Send a JSON partial update."""
        return self.client.patch(self.url, data, format="json")

    def test_update_and_response(self):
        """Persist all editable fields and return expanded assignments."""
        response = self._update_all_fields()
        self.assertEqual(response.status_code, 200)
        self._assert_update_representation(response.data)
        self._assert_saved_update()

    def _update_all_fields(self):
        """Send valid values for every editable task field."""
        return self.patch(
            title="Updated",
            description="Done",
            status="done",
            priority="high",
            assignee_id=self.other.pk,
            reviewer_id=self.user.pk,
            due_date="2026-12-28",
        )

    def _assert_update_representation(self, data):
        """Check expanded assignments and the update response schema."""
        self.assertEqual(
            set(data),
            set(
                (
                    "id title description status priority "
                    "assignee reviewer due_date"
                ).split()
            ),
        )
        self._assert_updated_assignments(data)

    def _assert_updated_assignments(self, data):
        """Check the assignee and reviewer identities."""
        self.assertEqual(
            data["assignee"],
            {
                "id": self.other.pk,
                "email": self.other.email,
                "fullname": self.other.fullname,
            },
        )
        self.assertEqual(data["reviewer"]["id"], self.user.pk)

    def _assert_saved_update(self):
        """Verify the scenario result."""
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Updated")
        self.assertEqual(self.task.description, "Done")
        self.assertEqual(self.task.status, "done")
        self.assertEqual(self.task.priority, "high")
        self.assertEqual(self.task.assignee_id, self.other.pk)
        self.assertEqual(self.task.reviewer_id, self.user.pk)
        self.assertEqual(str(self.task.due_date), "2026-12-28")

    def test_partial_update_preserves_omitted_fields(self):
        """Allow a single changed field without resetting other values."""
        self.assertEqual(self.patch(status="review").status_code, 200)
        self.task.refresh_from_db()
        self.assertEqual(self.task.status, "review")
        self.assertEqual(self.task.title, "Original")
        self.assertEqual(self.task.description, "Work")
        self.assertEqual(self.task.priority, "low")
        self.assertEqual(self.task.assignee_id, self.user.pk)
        self.assertEqual(self.task.reviewer_id, self.other.pk)
        self.assertEqual(self.task.board_id, self.board.pk)
        self.assertEqual(str(self.task.due_date), "2026-12-20")

    def test_clear_assignments(self):
        """Allow optional assignments to be explicitly removed."""
        response = self.patch(assignee_id=None, reviewer_id=None)
        self.assertEqual(response.status_code, 200)
        self.assertIsNone(response.data["assignee"])
        self.assertIsNone(response.data["reviewer"])
        self.task.refresh_from_db()
        self.assertIsNone(self.task.assignee_id)
        self.assertIsNone(self.task.reviewer_id)

    def test_invalid_assignments(self):
        """Reject nonmembers and nonexistent assignment IDs."""
        for field in ("assignee_id", "reviewer_id"):
            for value in (self.owner.pk, 999999):
                response = self.patch(**{field: value})
                self.assertEqual(response.status_code, 400)
                self.assertIn(field, response.data)
        self.task.refresh_from_db()
        self.assertEqual(self.task.assignee_id, self.user.pk)
        self.assertEqual(self.task.reviewer_id, self.other.pk)

    def test_invalid_fields_do_not_save_other_changes(self):
        """Reject invalid values atomically."""
        for field, value in (
            ("status", "invalid"),
            ("priority", "urgent"),
            ("due_date", "bad"),
            ("title", ""),
        ):
            response = self.patch(description="Changed", **{field: value})
            self.assertEqual(response.status_code, 400)
            self.assertIn(field, response.data)
        self.task.refresh_from_db()
        self.assertEqual(self.task.description, "Work")

    def test_board_change_forbidden(self):
        """Reject a board field even when it contains the current board."""
        other_board = Board.objects.create(title="Other", owner=self.user)
        for board_id in (self.board.pk, other_board.pk):
            response = self.patch(board=board_id, title="Changed")
            self.assertEqual(response.status_code, 400)
            self.assertIn("board", response.data)
        self.task.refresh_from_db()
        self.assertEqual(self.task.board_id, self.board.pk)
        self.assertEqual(self.task.title, "Original")

    def test_nonmembers_forbidden(self):
        """Reject both nonmember owners and users removed from the board."""
        token = Token.objects.create(user=self.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.patch(title="Changed").status_code, 403)
        self.board.members.remove(self.user)
        token = Token.objects.get(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(self.patch(title="Changed").status_code, 403)
        self.task.refresh_from_db()
        self.assertEqual(self.task.title, "Original")

    def test_authentication(self):
        """Require a valid token."""
        for header in ("", "Token invalid"):
            self.client.credentials(HTTP_AUTHORIZATION=header)
            self.assertEqual(self.patch(status="done").status_code, 401)

    def test_missing_task(self):
        """Return 404 for an unknown task."""
        response = self.client.patch(
            "/api/tasks/999999/", {"status": "done"}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_other_methods_not_allowed(self):
        """Expose only partial updates at this endpoint."""
        for method in ("get", "post", "put"):
            self.assertEqual(
                getattr(self.client, method)(self.url).status_code, 405
            )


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
        data = dict(
            board=self.board,
            title="Assigned task",
            description="Work",
            status="to-do",
            priority="high",
            due_date="2026-12-20",
        )
        return Task.objects.create(**data | changes)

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
        self.assertEqual(
            set(data),
            TASK_RESPONSE_FIELDS,
        )
        self._assert_assigned_task_details(data, task)

    def _assert_assigned_task_details(self, data, task):
        """Verify the scenario result."""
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
        self.board = Board.objects.create(
            title="Review board", owner=self.other
        )
        self.board.members.add(self.user, self.other)
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.url = "/api/tasks/reviewing/"

    def task(self, **changes):
        """Create a task with explicit review assignments."""
        data = dict(
            board=self.board,
            title="Review task",
            description="Work",
            status="to-do",
            priority="high",
            due_date="2026-12-20",
        )
        return Task.objects.create(**data | changes)

    def test_only_reviewing_tasks_are_returned_across_statuses(self):
        """Include every status while excluding other review assignments."""
        expected = [
            self.task(reviewer=self.user, status=status).pk
            for status in ("to-do", "in-progress", "review", "done")
        ]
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
        self.assertEqual(
            set(data),
            TASK_RESPONSE_FIELDS,
        )
        self.assertEqual(data["board"], task.board_id)
        self.assertEqual(data["assignee"]["id"], self.other.pk)
        self._assert_reviewer_details(data)

    def _assert_reviewer_details(self, data):
        """Verify expanded reviewer details and unchanged task values."""
        self.assertEqual(
            data["reviewer"],
            {
                "id": self.user.pk,
                "email": self.user.email,
                "fullname": self.user.fullname,
            },
        )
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
        self.user = users.create_user(
            email="member@example.com", password="test"
        )
        self.other = users.create_user(
            email="other@example.com", password="test"
        )
        self._prepare_creation_board(users)

    def _prepare_creation_board(self, users):
        """Verify the scenario result."""
        self.owner = users.create_user(
            email="owner@example.com", password="test"
        )
        self.board = Board.objects.create(title="Board", owner=self.owner)
        self.board.members.add(self.user, self.other)
        token = Token.objects.create(user=self.user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.data = self._valid_task_data()

    def post(self, **changes):
        """Post a variation of valid task input."""
        return self.client.post(
            "/api/tasks/", self.data | changes, format="json"
        )

    def test_create_with_assignments(self):
        """Return expanded users and persist their relations."""
        response = self.post(
            assignee_id=self.user.pk, reviewer_id=self.other.pk
        )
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
        for field, value in (
            ("status", "invalid"),
            ("priority", "urgent"),
            ("due_date", "bad"),
            ("title", ""),
        ):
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
        for field in (
            "ticket_count",
            "tasks_to_do_count",
            "tasks_high_prio_count",
        ):
            self.assertEqual(overview[field], 1)
        self._assert_board_deletion_removes_task()

    def _assert_board_deletion_removes_task(self):
        """Verify the scenario result."""
        token = Token.objects.create(user=self.owner)
        self.client.credentials(HTTP_AUTHORIZATION=f"Token {token.key}")
        self.assertEqual(
            self.client.delete(f"/api/boards/{self.board.pk}/").status_code,
            204,
        )
        self.assertFalse(Task.objects.exists())

    def _valid_task_data(self):
        """Build the scenario data used by this test."""
        return dict(
            board=self.board.pk,
            title="Task",
            description="Review",
            status="review",
            priority="medium",
            due_date="2026-12-20",
        )
