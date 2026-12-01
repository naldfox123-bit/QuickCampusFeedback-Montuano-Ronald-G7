from django.conf import settings
from django.db import models


class Feedback(models.Model):
    """One feedback entry written by a student (many Feedback rows belong to one User)."""

    class Category(models.TextChoices):
        FACILITIES = "FACILITIES", "Facilities"
        SERVICES = "SERVICES", "Services"
        ACADEMICS = "ACADEMICS", "Academics"
        SAFETY = "SAFETY", "Safety"
        OTHER = "OTHER", "Other"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="feedback_entries")
    title = models.CharField(max_length=100)
    category = models.CharField(max_length=20, choices=Category.choices)
    description = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "feedback"

    def __str__(self):
        return f"{self.title} ({self.get_category_display()})"
