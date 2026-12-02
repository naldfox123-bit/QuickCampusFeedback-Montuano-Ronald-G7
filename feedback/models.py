from django.conf import settings
from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.db import models
from django.db.models.functions import Lower


class Feedback(models.Model):
    """One feedback entry written by a student (many Feedback rows belong to one User)."""

    class Category(models.TextChoices):
        FACILITIES = "FACILITIES", "Facilities"
        SERVICES = "SERVICES", "Services"
        ACADEMICS = "ACADEMICS", "Academics"
        SAFETY = "SAFETY", "Safety"
        OTHER = "OTHER", "Other"

    # CASCADE: feedback has no meaning without its author, so deleting a user account
    # also deletes that student's own entries (no orphaned rows, no NULL authors).
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="feedback_entries")
    title = models.CharField(max_length=100, validators=[MinLengthValidator(5)])
    category = models.CharField(max_length=20, choices=Category.choices)
    description = models.TextField(validators=[MinLengthValidator(10), MaxLengthValidator(1000)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "feedback"
        indexes = [models.Index(fields=["user", "-created_at"], name="feedback_user_created_idx")]
        constraints = [
            # A student cannot reuse one of their own titles (case-insensitive), even if two
            # requests arrive at the same moment.
            models.UniqueConstraint(Lower("title"), "user", name="feedback_unique_title_per_user"),
            # Database-level safety net behind the form rules.
            models.CheckConstraint(condition=models.Q(title__regex=r"\S") & models.Q(description__regex=r"\S"),
                                   name="feedback_text_not_blank"),
            models.CheckConstraint(condition=models.Q(category__in=["FACILITIES", "SERVICES", "ACADEMICS",
                                                                    "SAFETY", "OTHER"]),
                                   name="feedback_valid_category"),
        ]

    def __str__(self):
        return f"{self.title} ({self.get_category_display()})"
