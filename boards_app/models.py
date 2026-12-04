"""Models for the boards_app application."""

from django.conf import settings
from django.db import models
from django.db.models import Count, Q

from tasks_app.models import Task


class BoardQuerySet(models.QuerySet):
    """Queryset that adds the member and task counters of a board."""

    def with_counts(self):
        """Annotate member and task counts without join inflation."""
        to_do = Q(tasks__status=Task.Status.TO_DO)
        high = Q(tasks__priority=Task.Priority.HIGH)
        return self.annotate(
            member_count=Count("members", distinct=True),
            ticket_count=Count("tasks", distinct=True),
            tasks_to_do_count=Count("tasks", filter=to_do, distinct=True),
            tasks_high_prio_count=Count("tasks", filter=high, distinct=True),
        )


class Board(models.Model):
    """A board owned by one user and shared with its members."""

    title = models.CharField(max_length=255)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="owned_boards",
    )
    members = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="member_boards", blank=True
    )

    objects = BoardQuerySet.as_manager()

    def __str__(self):
        """Return the board title."""
        return self.title
