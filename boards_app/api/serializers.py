"""Serializers for the boards_app API."""

from django.db import transaction
from rest_framework import serializers

from auth_app.api.serializers import UserSerializer
from tasks_app.api.serializers import NestedTaskSerializer

from ..models import Board


class BoardSerializer(serializers.ModelSerializer):
    """Validate board input and expose the board summary."""

    member_count = serializers.IntegerField(read_only=True)
    ticket_count = serializers.IntegerField(read_only=True)
    tasks_to_do_count = serializers.IntegerField(read_only=True)
    tasks_high_prio_count = serializers.IntegerField(read_only=True)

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

    @transaction.atomic
    def create(self, validated_data):
        """Create the board and its members in one transaction."""
        members = validated_data.pop("members", [])
        board = Board.objects.create(**validated_data)
        board.members.set(members)
        return Board.objects.with_counts().get(pk=board.pk)


class BoardDetailSerializer(serializers.ModelSerializer):
    """Expose a board with its members and tasks."""

    members = UserSerializer(many=True, read_only=True)
    tasks = NestedTaskSerializer(many=True, read_only=True)

    class Meta:
        model = Board
        fields = ("id", "title", "owner_id", "members", "tasks")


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
