from rest_framework import serializers

from ..models import Board


class BoardSerializer(serializers.ModelSerializer):
    """Validate board input and expose the documented overview fields."""

    member_count = serializers.IntegerField(source="members.count", read_only=True)
    ticket_count = serializers.IntegerField(read_only=True, default=0)
    tasks_to_do_count = serializers.IntegerField(read_only=True, default=0)
    tasks_high_prio_count = serializers.IntegerField(read_only=True, default=0)

    class Meta:
        model = Board
        fields = [
            "id", "title", "members", "member_count", "ticket_count",
            "tasks_to_do_count", "tasks_high_prio_count", "owner_id",
        ]
        read_only_fields = ["id", "owner_id"]
        extra_kwargs = {"members": {"write_only": True}}
