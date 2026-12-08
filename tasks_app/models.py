from django.conf import settings
from django.db import models


class Task(models.Model):
    """Store a board task with optional assignments."""

    STATUS_CHOICES = [
        (v, v) for v in ("to-do", "in-progress", "review", "done")
    ]
    PRIORITY_CHOICES = [(v, v) for v in ("low", "medium", "high")]
    board = models.ForeignKey(
        "kanban_app.Board", on_delete=models.CASCADE, related_name="tasks"
    )
    creator = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="created_tasks",
        null=True,
        blank=True,
    )
    title = models.CharField(max_length=255)
    description = models.TextField()
    status = models.CharField(max_length=20, choices=STATUS_CHOICES)
    priority = models.CharField(max_length=10, choices=PRIORITY_CHOICES)
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="assigned_tasks",
        null=True,
        blank=True,
    )
    reviewer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="reviewing_tasks",
        null=True,
        blank=True,
    )
    due_date = models.DateField()

    def __str__(self):
        """Return the task title."""
        return self.title


class Comment(models.Model):
    """Store a task comment with its author and creation time."""

    task = models.ForeignKey(
        Task, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="task_comments",
    )
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]

    def __str__(self):
        """Identify the comment by its task and a short content preview."""
        return f"{self.task}: {self.content[:50]}"
