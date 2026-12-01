from django.contrib import admin

from .models import Feedback


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    list_display = ("title", "category", "user", "created_at")
    list_filter = ("category",)
    search_fields = ("title", "description", "user__username")
