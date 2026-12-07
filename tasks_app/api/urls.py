"""URL routes for the tasks_app API."""

from django.urls import path

from .views import (
    TaskCommentDeleteView,
    TaskCommentListCreateView,
    TaskCreateView,
    TaskDetailView,
    TaskListView,
)

urlpatterns = [
    path("tasks/", TaskCreateView.as_view(), name="tasks"),
    path(
        "tasks/assigned-to-me/",
        TaskListView.as_view(user_field="assignee"),
        name="tasks-assigned",
    ),
    path(
        "tasks/reviewing/",
        TaskListView.as_view(user_field="reviewer"),
        name="tasks-reviewing",
    ),
    path("tasks/<int:pk>/", TaskDetailView.as_view(), name="task-detail"),
    path(
        "tasks/<int:task_id>/comments/",
        TaskCommentListCreateView.as_view(),
        name="task-comments",
    ),
    path(
        "tasks/<int:task_id>/comments/<int:pk>/",
        TaskCommentDeleteView.as_view(),
        name="task-comment-detail",
    ),
]
