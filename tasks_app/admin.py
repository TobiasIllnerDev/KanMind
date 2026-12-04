from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Expose tasks in the admin."""

    list_display = ["id", "title", "board", "status", "priority"]
    list_filter = ["status", "priority"]
    search_fields = ["title", "description"]
