"""Django Admin configuration for the boards_app application."""

from django.contrib import admin

from .models import Board


@admin.register(Board)
class BoardAdmin(admin.ModelAdmin):
    """Admin for boards and their membership."""

    list_display = ("title", "owner")
    filter_horizontal = ("members",)
