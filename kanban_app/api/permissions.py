from rest_framework.permissions import BasePermission


class IsBoardOwnerOrMember(BasePermission):
    """Allow owner/member access, reserving deletion for the owner."""

    def has_object_permission(self, request, view, obj):
        """Check ownership separately from the membership relation."""
        if request.method == "DELETE":
            return obj.owner_id == request.user.pk
        return (
            obj.owner_id == request.user.pk
            or obj.members.filter(pk=request.user.pk).exists()
        )
