"""Django Admin configuration for the tasks_app application."""

from django.contrib import admin

from .models import Comment, Task


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Admin for comments."""

    list_display = ("task", "author", "created_at")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Admin for tasks."""

    list_display = ("title", "board", "status", "priority", "due_date")
    list_filter = ("status", "priority")
