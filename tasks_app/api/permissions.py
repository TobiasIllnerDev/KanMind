from rest_framework.permissions import BasePermission


class IsTaskBoardMember(BasePermission):
    """Require membership in the board that owns the task."""

    message = "You must be a member of this board."

    def has_object_permission(self, request, view, obj):
        """Ownership alone does not grant permission to update tasks."""
        return obj.board.members.filter(pk=request.user.pk).exists()


class IsTaskCreatorOrBoardOwner(BasePermission):
    """Reserve deletion for the task creator or board owner."""

    message = "Only the task creator or board owner can delete this task."

    def has_object_permission(self, request, view, obj):
        """Allow deletion independently of current board membership."""
        return request.user.pk in (obj.creator_id, obj.board.owner_id)
