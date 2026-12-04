"""App configuration for the tasks_app application."""

from django.apps import AppConfig


class TasksAppConfig(AppConfig):
    """Configuration of the tasks_app application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'tasks_app'
