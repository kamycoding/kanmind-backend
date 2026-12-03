"""Models for the auth_app application."""

from typing import ClassVar

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.db.models.functions import Lower


class UserManager(BaseUserManager):
    """Manager for a User model that authenticates with email."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra_fields):
        """Create and save a user with a hashed password."""
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra_fields):
        """Create a regular user."""
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra_fields)

    def create_superuser(self, email, password=None, **extra_fields):
        """Create a superuser with staff and superuser flags enforced."""
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError("Superuser needs is_staff and is_superuser True.")
        return self._create_user(email, password, **extra_fields)


class User(AbstractUser):
    """Custom user identified by a unique email instead of a username."""

    username = None
    email = models.EmailField("email address", unique=True)
    fullname = models.CharField(max_length=150)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: ClassVar[list[str]] = ["fullname"]

    objects = UserManager()  # pyright: ignore[reportAssignmentType]

    class Meta:
        constraints: ClassVar[list[models.BaseConstraint]] = [
            models.UniqueConstraint(
                Lower("email"), name="unique_user_email_case_insensitive"
            )
        ]

    def save(self, *args, **kwargs):
        """Normalize the email, reject an empty one, and save the user."""
        self.email = (self.email or "").strip().lower()
        if not self.email:
            raise ValueError("The email address must be set.")
        super().save(*args, **kwargs)

    def __str__(self):
        """Return the email address as the readable representation."""
        return self.email
