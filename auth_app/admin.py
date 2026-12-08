from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.forms import UserChangeForm, UserCreationForm

from .models import User


class AccountCreationForm(UserCreationForm):
    """Create email-based users with Django's password validation."""

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ["email", "fullname"]


class AccountChangeForm(UserChangeForm):
    """Edit email-based users while preserving password hashing."""

    class Meta(UserChangeForm.Meta):
        model = User
        fields = "__all__"


@admin.register(User)
class AccountAdmin(UserAdmin):
    """Manage accounts without the removed username field."""

    form = AccountChangeForm
    add_form = AccountCreationForm
    list_display = ["email", "fullname", "is_staff", "is_active"]
    ordering = ["email"]
    search_fields = ["email", "fullname"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Personal information", {"fields": ["fullname"]}),
        (
            "Permissions",
            {
                "fields": [
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                ]
            },
        ),
        ("Important dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (
            None,
            {
                "classes": ["wide"],
                "fields": ["email", "fullname", "password1", "password2"],
            },
        )
    ]
