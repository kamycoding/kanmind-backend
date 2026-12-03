"""API views for the boards_app application."""

from django.db.models import Count, Q
from rest_framework import generics

from ..models import Board
from .permissions import IsBoardOwner, IsBoardOwnerOrMember
from .serializers import (
    BoardDetailSerializer,
    BoardSerializer,
    BoardUpdateSerializer,
)


class BoardListCreateView(generics.ListCreateAPIView):
    """List the user's boards or create a board owned by the user."""

    serializer_class = BoardSerializer

    def get_queryset(self):
        """Return boards the user owns or belongs to, with member counts."""
        user = self.request.user
        return (
            Board.objects.filter(
                Q(owner=user) | Q(pk__in=user.member_boards.values("pk"))
            )
            .annotate(member_count=Count("members"))
            .order_by("id")
        )

    def perform_create(self, serializer):
        """Assign the requesting user as the owner."""
        serializer.save(owner=self.request.user)


class BoardDetailView(generics.RetrieveUpdateDestroyAPIView):
    """Retrieve, partially update or delete a single board."""

    queryset = Board.objects.select_related("owner").prefetch_related(
        "members"
    )
    http_method_names = ("get", "patch", "delete", "head", "options")

    def get_serializer_class(self):
        """Use the update contract for PATCH and the detail one otherwise."""
        if self.request.method == "PATCH":
            return BoardUpdateSerializer
        return BoardDetailSerializer

    def get_permissions(self):
        """Restrict deletion to the owner and the rest to board users."""
        is_delete = self.request.method == "DELETE"
        board_permission = IsBoardOwner if is_delete else IsBoardOwnerOrMember
        return [*super().get_permissions(), board_permission()]
