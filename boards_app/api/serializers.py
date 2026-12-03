"""Serializers for the boards_app API."""

from django.db import transaction
from rest_framework import serializers

from auth_app.api.serializers import UserSerializer

from ..models import Board


class BoardSerializer(serializers.ModelSerializer):
    """Validate board input and expose the board summary."""

    member_count = serializers.IntegerField(read_only=True)
    ticket_count = serializers.SerializerMethodField(method_name="get_zero")
    tasks_to_do_count = serializers.SerializerMethodField(
        method_name="get_zero"
    )
    tasks_high_prio_count = serializers.SerializerMethodField(
        method_name="get_zero"
    )

    class Meta:
        model = Board
        fields = (
            "id",
            "title",
            "members",
            "member_count",
            "ticket_count",
            "tasks_to_do_count",
            "tasks_high_prio_count",
            "owner_id",
        )
        extra_kwargs = {"members": {"write_only": True}}

    def get_zero(self, board):
        """Return 0 until Task exists; replace with real annotations."""
        return 0

    @transaction.atomic
    def create(self, validated_data):
        """Create the board and its members in one transaction."""
        members = validated_data.pop("members", [])
        board = Board.objects.create(**validated_data)
        board.members.set(members)
        board.member_count = board.members.count()
        return board


class BoardDetailSerializer(serializers.ModelSerializer):
    """Expose a board with its members and tasks."""

    members = UserSerializer(many=True, read_only=True)
    tasks = serializers.SerializerMethodField()

    class Meta:
        model = Board
        fields = ("id", "title", "owner_id", "members", "tasks")

    def get_tasks(self, board):
        """Return no tasks until Task exists; replace with real data."""
        return []


class BoardUpdateSerializer(serializers.ModelSerializer):
    """Update a board's title and membership, never its owner."""

    owner_data = UserSerializer(source="owner", read_only=True)
    members_data = UserSerializer(source="members", many=True, read_only=True)

    class Meta:
        model = Board
        fields = ("id", "title", "members", "owner_data", "members_data")
        extra_kwargs = {"members": {"write_only": True}}

    @transaction.atomic
    def update(self, instance, validated_data):
        """Save the title and replace the members in one transaction."""
        return super().update(instance, validated_data)
