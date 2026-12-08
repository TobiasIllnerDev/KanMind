from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied

from kanban_app.api.serializers import BoardMemberSerializer
from kanban_app.models import Board
from tasks_app.models import Comment, Task


class CommentSerializer(serializers.ModelSerializer):
    """Expose the documented comment fields and author fullname."""

    author = serializers.CharField(source="author.fullname", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "created_at", "author", "content"]
        read_only_fields = ["id", "created_at", "author"]


class BoardReferenceField(serializers.IntegerField):
    """Resolve board IDs while preserving the documented 404 response."""

    def to_internal_value(self, data):
        """Resolve validated integer input to a board instance."""
        return get_object_or_404(Board, pk=super().to_internal_value(data))

    def to_representation(self, value):
        """Return the referenced board ID."""
        return value.pk


class TaskCreateSerializer(serializers.ModelSerializer):
    """Validate membership and expose task details."""

    board = BoardReferenceField()
    assignee_id = serializers.PrimaryKeyRelatedField(
        source="assignee",
        queryset=get_user_model().objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    reviewer_id = serializers.PrimaryKeyRelatedField(
        source="reviewer",
        queryset=get_user_model().objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    assignee = BoardMemberSerializer(read_only=True)
    reviewer = BoardMemberSerializer(read_only=True)
    comments_count = serializers.IntegerField(
        source="comments.count", read_only=True
    )

    class Meta:
        model = Task
        fields = [
            "id",
            "board",
            "title",
            "description",
            "status",
            "priority",
            "assignee_id",
            "reviewer_id",
            "assignee",
            "reviewer",
            "due_date",
            "comments_count",
        ]
        read_only_fields = ["id"]

    def validate_board(self, board):
        """Require actual membership, including for board owners."""
        user = self.context["request"].user
        if not board.members.filter(pk=user.pk).exists():
            raise PermissionDenied("You must be a member of this board.")
        return board

    def validate(self, attrs):
        """Restrict optional assignments to members of this board."""
        for field in ("assignee", "reviewer"):
            user = attrs.get(field)
            if user and not attrs["board"].members.filter(pk=user.pk).exists():
                raise serializers.ValidationError(
                    {f"{field}_id": "User must be a member of this board."}
                )
        return attrs


class TaskUpdateSerializer(serializers.ModelSerializer):
    """Update task fields without changing the board."""

    assignee_id = serializers.PrimaryKeyRelatedField(
        source="assignee",
        queryset=get_user_model().objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    reviewer_id = serializers.PrimaryKeyRelatedField(
        source="reviewer",
        queryset=get_user_model().objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    assignee = BoardMemberSerializer(read_only=True)
    reviewer = BoardMemberSerializer(read_only=True)

    class Meta:
        model = Task
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "assignee_id",
            "reviewer_id",
            "assignee",
            "reviewer",
            "due_date",
        ]
        read_only_fields = ["id"]

    def validate(self, attrs):
        """Keep the board fixed and validate optional assignments."""
        if "board" in self.initial_data:
            raise serializers.ValidationError(
                {"board": "Changing the board is not allowed."}
            )
        members = self.instance.board.members
        for field in ("assignee", "reviewer"):
            user = attrs.get(field)
            if user and not members.filter(pk=user.pk).exists():
                raise serializers.ValidationError(
                    {f"{field}_id": "User must be a member of this board."}
                )
        return attrs
