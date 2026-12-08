from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse_lazy
from django.views.generic import (CreateView, DeleteView, DetailView, ListView,
                                  UpdateView)

from accounts.models import CustomUser

from .forms import DAILY_LIMIT, LIMIT_MESSAGE, FeedbackForm, recent_submissions
from .mixins import RoleRequiredMixin
from .models import Feedback

STUDENT = CustomUser.Role.STUDENT
ADMIN = CustomUser.Role.ADMIN


class FeedbackListView(LoginRequiredMixin, ListView):
    """Read: every logged-in user can browse all feedback, with search, filter and sort."""
    model = Feedback
    template_name = 'feedback/list.html'
    context_object_name = 'feedback_list'
    paginate_by = 10

    def get_queryset(self):
        qs = Feedback.objects.select_related('user')
        q = self.request.GET.get('q', '').strip()
        category = self.request.GET.get('category', '')
        if q:
            qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
        if category in Feedback.Category.values:
            qs = qs.filter(category=category)
        if self.request.GET.get('sort') == 'oldest':
            return qs.order_by('created_at', 'pk')
        return qs.order_by('-created_at', '-pk')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop('page', None)
        ctx.update({
            'q': self.request.GET.get('q', '').strip(),
            'category': self.request.GET.get('category', ''),
            'sort': self.request.GET.get('sort', 'newest'),
            'categories': Feedback.Category.choices,
            'querystring': params.urlencode(),
        })
        return ctx


class FeedbackDetailView(LoginRequiredMixin, DetailView):
    """Any logged-in user may read an entry (authors are shown as 'Anonymous student' to
    other students); only the owner can edit it and only the owner or an admin can delete it."""
    queryset = Feedback.objects.select_related('user')
    template_name = 'feedback/detail.html'
    context_object_name = 'fb'


class MyFeedbackListView(RoleRequiredMixin, ListView):
    """Read: a student's own feedback."""
    allowed_roles = (STUDENT,)
    template_name = 'feedback/my_list.html'
    context_object_name = 'feedback_list'
    paginate_by = 10

    def get_queryset(self):
        return Feedback.objects.filter(user=self.request.user).order_by('-created_at', '-pk')


class FeedbackFormMixin:
    http_method_names = ['get', 'post', 'head', 'options']  # changes are POST-only
    form_class = FeedbackForm
    template_name = 'feedback/form.html'
    success_url = reverse_lazy('feedback:mine')

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs['user'] = self.request.user
        return kwargs

    def form_invalid(self, form):
        messages.error(self.request, 'Please fix the errors below.')
        return super().form_invalid(form)

    def save_safely(self, form):
        """Save inside a savepoint; a database-level duplicate (two requests at once) becomes a
        normal form error instead of a crash. Returns the redirect, or None if it failed."""
        try:
            with transaction.atomic():
                return super().form_valid(form)
        except IntegrityError:
            form.add_error('title', 'You already submitted feedback with this title.')
            return None


class FeedbackCreateView(RoleRequiredMixin, FeedbackFormMixin, CreateView):
    """Create: students submit feedback; it is linked to the logged-in user."""
    allowed_roles = (STUDENT,)
    model = Feedback

    def form_valid(self, form):
        user = self.request.user
        form.instance.user = user
        with transaction.atomic():
            # Lock the user's row so two simultaneous requests cannot both pass the
            # "5 per 24 hours" check (check + insert happen as one atomic step).
            CustomUser.objects.select_for_update().get(pk=user.pk)
            if recent_submissions(user) >= DAILY_LIMIT:
                form.add_error(None, LIMIT_MESSAGE)
                return self.form_invalid(form)
            response = self.save_safely(form)
        if response is None:
            return self.form_invalid(form)
        messages.success(self.request, 'Thank you! Your feedback was submitted.')
        return response


class FeedbackUpdateView(RoleRequiredMixin, FeedbackFormMixin, UpdateView):
    """Update: a student can only edit their own feedback (others return 404)."""
    allowed_roles = (STUDENT,)

    def get_queryset(self):
        return Feedback.objects.filter(user=self.request.user)

    def form_valid(self, form):
        response = self.save_safely(form)
        if response is None:
            return self.form_invalid(form)
        messages.success(self.request, 'Your feedback was updated.')
        return response


class FeedbackDeleteView(RoleRequiredMixin, DeleteView):
    """Delete: owners delete their own feedback; administrators can delete any (moderation)."""
    allowed_roles = (STUDENT, ADMIN)
    template_name = 'feedback/confirm_delete.html'
    # GET only shows the confirmation page; the delete itself needs a POST (never GET/DELETE).
    http_method_names = ['get', 'post', 'head', 'options']

    def get_queryset(self):
        if self.request.user.role == ADMIN:
            return Feedback.objects.all()
        return Feedback.objects.filter(user=self.request.user)

    def get_success_url(self):
        if self.request.user.role == ADMIN:
            return reverse_lazy('feedback:list')
        return reverse_lazy('feedback:mine')

    def form_valid(self, form):
        messages.success(self.request, 'The feedback was deleted.')
        return super().form_valid(form)
