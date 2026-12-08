from django.contrib.auth import get_user_model
from rest_framework import serializers

from ..models import Board


class EmailCheckSerializer(serializers.Serializer):
    """Validate the required email query parameter."""

    email = serializers.EmailField()


class BoardSerializer(serializers.ModelSerializer):
    """Validate board input and expose the documented overview fields."""

    member_count = serializers.IntegerField(
        source="members.count", read_only=True
    )
    ticket_count = serializers.IntegerField(
        source="tasks.count", read_only=True
    )
    tasks_to_do_count = serializers.SerializerMethodField()
    tasks_high_prio_count = serializers.SerializerMethodField()

    def get_tasks_to_do_count(self, board):
        """Count tasks waiting to be started."""
        return board.tasks.filter(status="to-do").count()

    def get_tasks_high_prio_count(self, board):
        """Count high priority tasks."""
        return board.tasks.filter(priority="high").count()

    class Meta:
        model = Board
        fields = [
            "id",
            "title",
            "members",
            "member_count",
            "ticket_count",
            "tasks_to_do_count",
            "tasks_high_prio_count",
            "owner_id",
        ]
        read_only_fields = ["id", "owner_id"]
        extra_kwargs = {"members": {"write_only": True}}


class BoardMemberSerializer(serializers.ModelSerializer):
    """Expose only the user fields required by board membership responses."""

    class Meta:
        model = get_user_model()
        fields = ["id", "email", "fullname"]
        read_only_fields = fields


class BoardDetailSerializer(serializers.ModelSerializer):
    """Expose board details and their tasks."""

    members = BoardMemberSerializer(many=True, read_only=True)
    tasks = serializers.SerializerMethodField()

    def get_tasks(self, board):
        """Serialize related tasks using their documented detail fields."""
        from tasks_app.api.serializers import TaskCreateSerializer

        return TaskCreateSerializer(board.tasks.all(), many=True).data

    class Meta:
        model = Board
        fields = ["id", "title", "owner_id", "members", "tasks"]
        read_only_fields = fields


class BoardUpdateSerializer(serializers.ModelSerializer):
    """Update title and membership, returning expanded user data."""

    owner_data = BoardMemberSerializer(source="owner", read_only=True)
    members_data = BoardMemberSerializer(
        source="members", many=True, read_only=True
    )

    class Meta:
        model = Board
        fields = ["id", "title", "owner_data", "members_data", "members"]
        read_only_fields = ["id"]
        extra_kwargs = {"members": {"write_only": True}}
