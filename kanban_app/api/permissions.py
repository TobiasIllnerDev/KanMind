from rest_framework.permissions import BasePermission


class IsBoardOwnerOrMember(BasePermission):
    """Allow access only to the board owner or an explicit member."""

    def has_object_permission(self, request, view, obj):
        """Check ownership separately from the membership relation."""
        return (
            obj.owner_id == request.user.pk
            or obj.members.filter(pk=request.user.pk).exists()
        )
