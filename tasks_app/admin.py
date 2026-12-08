from django.contrib import admin

from .models import Comment, Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Expose tasks in the admin."""

    list_display = ["id", "title", "board", "status", "priority"]
    list_filter = ["status", "priority"]
    search_fields = ["title", "description"]
    list_select_related = ["board"]


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Inspect task comments and their authors."""

    list_display = ["id", "task", "author", "created_at"]
    search_fields = ["content", "task__title", "author__email"]
    list_select_related = ["task", "author"]
    readonly_fields = ["created_at"]
