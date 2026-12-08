"""Shared task fixtures for API tests."""

from .models import Task

TASK_RESPONSE_FIELDS = set(
    "id board title description status priority assignee reviewer "
    "due_date comments_count".split()
)


def create_task(**changes):
    """Create a task with valid defaults and explicit scenario overrides."""
    values = {
        "description": "Work",
        "status": "to-do",
        "priority": "low",
        "due_date": "2026-12-20",
    }
    return Task.objects.create(**(values | changes))
