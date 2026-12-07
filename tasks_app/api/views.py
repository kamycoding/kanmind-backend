"""API views for the tasks_app application."""

from django.db.models import Count
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from ..models import Comment, Task
from .permissions import (
    IsCommentAuthor,
    IsTaskBoardMember,
    IsTaskCreatorOrBoardOwner,
)
from .serializers import (
    CommentSerializer,
    TaskSerializer,
    TaskUpdateSerializer,
)


class TaskCreateView(generics.CreateAPIView):
    """Create a task with the requesting user as its creator."""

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
        """Return the user's tasks on their boards, with comment counts."""
        user = self.request.user
        return (
            Task.objects.filter(**{self.user_field: user}, board__members=user)
            .select_related("assignee", "reviewer")
            .annotate(comments_count=Count("comments"))
        )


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


class TaskCommentListCreateView(generics.ListCreateAPIView):
    """List or create the comments of a task on the user's board."""

    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated, IsTaskBoardMember]

    def initial(self, request, *args, **kwargs):
        """Load the URL's task and check board membership before handling."""
        super().initial(request, *args, **kwargs)
        self.task = generics.get_object_or_404(
            Task.objects.select_related("board"), pk=self.kwargs["task_id"]
        )
        self.check_object_permissions(request, self.task)

    def get_queryset(self):
        """Return the task's comments in chronological order."""
        return self.task.comments.select_related("author")

    def perform_create(self, serializer):
        """Attach the comment to the URL's task and the requesting user."""
        serializer.save(task=self.task, author=self.request.user)


class TaskCommentDeleteView(generics.DestroyAPIView):
    """Delete a comment of the URL's task written by the user."""

    permission_classes = [IsAuthenticated, IsCommentAuthor]

    def get_queryset(self):
        """Return only the comments that belong to the URL's task."""
        return Comment.objects.filter(task_id=self.kwargs["task_id"])
