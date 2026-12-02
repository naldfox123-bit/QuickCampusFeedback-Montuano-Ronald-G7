from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render

from accounts.decorators import role_required
from accounts.models import CustomUser
from feedback.models import Feedback


@login_required
def home_view(request):
    """Send each user to the dashboard for their role."""
    if request.user.role == CustomUser.Role.ADMIN:
        return redirect('dashboard:admin_panel')
    return redirect('dashboard:student_home')


@role_required(CustomUser.Role.STUDENT)
def student_home_view(request):
    mine = Feedback.objects.filter(user=request.user)
    return render(request, 'dashboard/home.html', {
        'my_count': mine.count(),
        'recent_feedback': mine[:5],
        'total_count': Feedback.objects.count(),
    })


@role_required(CustomUser.Role.ADMIN)
def admin_panel_view(request):
    students = CustomUser.objects.filter(role=CustomUser.Role.STUDENT)
    counts = dict(Feedback.objects.values_list('category').annotate(n=Count('id')))
    by_category = [(label, counts.get(value, 0)) for value, label in Feedback.Category.choices]
    return render(request, 'dashboard/admin_panel.html', {
        'student_count': students.count(),
        'recent_students': students.order_by('-date_joined')[:10],
        'feedback_count': Feedback.objects.count(),
        'by_category': by_category,
        'recent_feedback': Feedback.objects.select_related('user')[:5],
    })
