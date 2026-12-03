"""URL routes for the boards_app API."""

from django.urls import path

from .views import BoardListCreateView

urlpatterns = [
    path("boards/", BoardListCreateView.as_view(), name="boards"),
]
