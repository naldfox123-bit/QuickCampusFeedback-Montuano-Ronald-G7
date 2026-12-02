from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import Feedback

DAILY_LIMIT = 5  # business rule: at most 5 new feedback entries per student per 24 hours


def recent_submissions(user):
    """How many entries this user created in the last 24 hours."""
    since = timezone.now() - timedelta(hours=24)
    return Feedback.objects.filter(user=user, created_at__gte=since).count()


LIMIT_MESSAGE = f"You can submit at most {DAILY_LIMIT} feedback entries every 24 hours."


class FeedbackForm(forms.ModelForm):
    class Meta:
        model = Feedback
        fields = ("title", "category", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 5})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user

    def clean_title(self):
        title = " ".join(self.cleaned_data["title"].split())
        if len(title) < 5:
            raise forms.ValidationError("Title must be at least 5 characters.")
        duplicate = Feedback.objects.filter(user=self.user, title__iexact=title)
        if self.instance.pk:
            duplicate = duplicate.exclude(pk=self.instance.pk)
        if duplicate.exists():
            raise forms.ValidationError("You already submitted feedback with this title.")
        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) < 10:
            raise forms.ValidationError("Description must be at least 10 characters.")
        return description

    def clean(self):
        cleaned = super().clean()
        if not self.instance.pk and self.user is not None:
            if recent_submissions(self.user) >= DAILY_LIMIT:
                raise forms.ValidationError(LIMIT_MESSAGE)
        return cleaned
