"""API views for the boards_app application."""

from django.db.models import Count, Q
from rest_framework import generics

from ..models import Board
from .serializers import BoardSerializer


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
