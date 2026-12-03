"""Object-level permissions for the boards_app API."""

from rest_framework.permissions import BasePermission


class IsBoardOwner(BasePermission):
    """Allow only the owner of a board."""

    def has_object_permission(self, request, view, obj):
        """Return whether the user owns the board."""
        return obj.owner_id == request.user.pk


class IsBoardOwnerOrMember(IsBoardOwner):
    """Allow the owner and the members of a board."""

    def has_object_permission(self, request, view, obj):
        """Return whether the user owns or belongs to the board."""
        return (
            super().has_object_permission(request, view, obj)
            or request.user in obj.members.all()
        )
