"""Serializers for the tasks_app API."""

from django.contrib.auth import get_user_model
from rest_framework import serializers
from rest_framework.exceptions import NotFound, PermissionDenied

from auth_app.api.serializers import UserSerializer
from boards_app.models import Board

from ..models import Comment, Task

User = get_user_model()


class BoardField(serializers.PrimaryKeyRelatedField):
    """Board reference that answers an unknown board with HTTP 404."""

    def fail(self, key, **kwargs):
        """Raise NotFound instead of a validation error for a missing board."""
        if key == "does_not_exist":
            raise NotFound("Board not found.")
        super().fail(key, **kwargs)


class TaskSerializer(serializers.ModelSerializer):
    """Validate task input and expose the task contract."""

    board = BoardField(queryset=Board.objects.all())
    assignee = UserSerializer(read_only=True)
    reviewer = UserSerializer(read_only=True)
    assignee_id = serializers.PrimaryKeyRelatedField(
        source="assignee",
        queryset=User.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    reviewer_id = serializers.PrimaryKeyRelatedField(
        source="reviewer",
        queryset=User.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    comments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Task
        fields = (
            "id",
            "board",
            "title",
            "description",
            "status",
            "priority",
            "assignee",
            "reviewer",
            "assignee_id",
            "reviewer_id",
            "due_date",
            "comments_count",
        )

    def create(self, validated_data):
        """Create the task, which has no comments yet."""
        task = super().create(validated_data)
        task.comments_count = 0
        return task

    def validate_board(self, board):
        """Allow only members of the board to create tasks on it."""
        user = self.context["request"].user
        if not board.members.filter(pk=user.pk).exists():
            raise PermissionDenied
        return board

    def validate(self, attrs):
        """Require the effective assignee and reviewer to be board members."""
        board = attrs.get("board") or self.instance.board
        members = board.members.all()
        for role in ("assignee", "reviewer"):
            user = attrs.get(role, getattr(self.instance, role, None))
            if user is not None and user not in members:
                raise serializers.ValidationError(
                    {f"{role}_id": "User is not a member of the board."}
                )
        return attrs


class NestedTaskSerializer(TaskSerializer):
    """Expose a task inside its board, without the board reference."""

    class Meta(TaskSerializer.Meta):
        fields = tuple(f for f in TaskSerializer.Meta.fields if f != "board")


class TaskUpdateSerializer(TaskSerializer):
    """Update a task's fields while keeping it on its board."""

    class Meta(TaskSerializer.Meta):
        fields = tuple(
            f
            for f in TaskSerializer.Meta.fields
            if f not in ("board", "comments_count")
        )


class CommentSerializer(serializers.ModelSerializer):
    """Validate comment content and expose the author's full name."""

    author = serializers.CharField(source="author.fullname", read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "created_at", "author", "content")
