"""API views for the tasks_app application."""

from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from ..models import Task
from .permissions import IsTaskBoardMember, IsTaskCreatorOrBoardOwner
from .serializers import TaskSerializer, TaskUpdateSerializer


class TaskCreateView(generics.CreateAPIView):
    """Create a task created by the requesting user."""

    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]

    def perform_create(self, serializer):
        """Assign the requesting user as the creator."""
        serializer.save(creator=self.request.user)


class TaskListView(generics.ListAPIView):
    """List the tasks where the user holds the role named by user_field."""

    serializer_class = TaskSerializer
    permission_classes = [IsAuthenticated]
    user_field = None

    def get_queryset(self):
        """Return the user's tasks with their assignee and reviewer."""
        return Task.objects.filter(
            **{self.user_field: self.request.user}
        ).select_related("assignee", "reviewer")


class TaskDetailView(generics.UpdateAPIView, generics.DestroyAPIView):
    """Partially update or delete a single task."""

    queryset = Task.objects.select_related("board", "assignee", "reviewer")
    serializer_class = TaskUpdateSerializer
    permission_classes = [IsAuthenticated]
    http_method_names = ("patch", "delete", "options")

    def get_permissions(self):
        """Restrict deletion to creator or owner, updates to members."""
        is_delete = self.request.method == "DELETE"
        task_permission = (
            IsTaskCreatorOrBoardOwner if is_delete else IsTaskBoardMember
        )
        return [*super().get_permissions(), task_permission()]
