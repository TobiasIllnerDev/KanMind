from django.contrib import admin

from .models import Board


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    """Manage board ownership and membership."""

    list_display = ["id", "title", "owner"]
    search_fields = ["title", "owner__email"]
    list_select_related = ["owner"]
    filter_horizontal = ["members"]
