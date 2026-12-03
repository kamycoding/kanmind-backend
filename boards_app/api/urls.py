"""URL routes for the boards_app API."""

from django.urls import path

from .views import BoardDetailView, BoardListCreateView

urlpatterns = [
    path("boards/", BoardListCreateView.as_view(), name="boards"),
    path("boards/<int:pk>/", BoardDetailView.as_view(), name="board-detail"),
]
