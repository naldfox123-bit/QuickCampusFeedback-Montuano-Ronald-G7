from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include('accounts.urls')),
    path('feedback/', include('feedback.urls')),
    path('', include('dashboard.urls')),
]

# Friendly error pages (templates/404.html, 403.html, 500.html) are used when DEBUG is False.
handler404 = 'django.views.defaults.page_not_found'
handler500 = 'django.views.defaults.server_error'
