"""Django Admin configuration for the tasks_app application."""

from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    """Admin for tasks."""

    list_display = ("title", "board", "status", "priority", "due_date")
    list_filter = ("status", "priority")
