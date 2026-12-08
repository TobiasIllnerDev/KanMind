"""Smoke tests for admin forms and the local frontend connection."""

from django.contrib import admin
from django.test import TestCase

from auth_app.admin import AccountCreationForm
from auth_app.models import User
from kanban_app.models import Board
from tasks_app.models import Comment, Task


class AdminAndFrontendTests(TestCase):
    """Verify the submission's admin and browser integration requirements."""

    def test_domain_models_registered(self):
        """Expose all application models through the admin."""
        for model in (User, Board, Task, Comment):
            self.assertTrue(admin.site.is_registered(model))

    def test_admin_model_pages(self):
        """Render application lists and creation forms for a staff account."""
        user = User.objects.create_superuser(
            email="staff@example.com", password="Admin-password-7284!"
        )
        self.client.force_login(user)
        self._assert_admin_pages_render()

    def _assert_admin_pages_render(self):
        """Check model lists and add forms for the authenticated staff user."""
        for app, model in (
            ("auth_app", "user"),
            ("kanban_app", "board"),
            ("tasks_app", "task"),
            ("tasks_app", "comment"),
        ):
            for suffix in ("", "add/"):
                url = f"/admin/{app}/{model}/{suffix}"
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_admin_creates_email_account_with_hashed_password(self):
        """Create users without username and store only a password hash."""
        form = AccountCreationForm(
            data={
                "email": "admin-created@example.com",
                "fullname": "Admin Created",
                "password1": "Uncommon-password-7284!",
                "password2": "Uncommon-password-7284!",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertTrue(user.check_password("Uncommon-password-7284!"))

    def test_local_frontend_preflight(self):
        """Allow the frontend's token-authenticated JSON requests."""
        response = self.client.options(
            "/api/boards/",
            HTTP_ORIGIN="http://127.0.0.1:5500",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization,content-type",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Access-Control-Allow-Origin"], "http://127.0.0.1:5500"
        )

    def test_unrelated_origin_not_allowed(self):
        """Keep the frontend allowance restricted to configured origins."""
        response = self.client.options(
            "/api/boards/",
            HTTP_ORIGIN="https://unrelated.example",
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
        )
        self.assertNotIn("Access-Control-Allow-Origin", response)
