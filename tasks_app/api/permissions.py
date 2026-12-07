"""Object-level permissions for the tasks_app API."""

from rest_framework.permissions import BasePermission


class IsTaskBoardMember(BasePermission):
    """Allow only members of the task's board."""

    def has_object_permission(self, request, view, obj):
        """Return whether the user belongs to the task's board."""
        return obj.board.members.filter(pk=request.user.pk).exists()


class IsTaskCreatorOrBoardOwner(BasePermission):
    """Allow only the task's creator and the owner of its board."""

    def has_object_permission(self, request, view, obj):
        """Return whether the user created the task or owns its board."""
        return request.user.pk in (obj.creator_id, obj.board.owner_id)


class IsCommentAuthor(BasePermission):
    """Allow only the author of a comment."""

    def has_object_permission(self, request, view, obj):
        """Return whether the user wrote the comment."""
        return obj.author_id == request.user.pk
