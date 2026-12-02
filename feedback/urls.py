from django.urls import path

from .views import (FeedbackCreateView, FeedbackDeleteView, FeedbackDetailView,
                    FeedbackListView, FeedbackUpdateView, MyFeedbackListView)

app_name = 'feedback'

urlpatterns = [
    path('', FeedbackListView.as_view(), name='list'),
    path('<int:pk>/', FeedbackDetailView.as_view(), name='detail'),
    path('mine/', MyFeedbackListView.as_view(), name='mine'),
    path('new/', FeedbackCreateView.as_view(), name='create'),
    path('<int:pk>/edit/', FeedbackUpdateView.as_view(), name='update'),
    path('<int:pk>/delete/', FeedbackDeleteView.as_view(), name='delete'),
]
