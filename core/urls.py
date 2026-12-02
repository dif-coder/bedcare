from django.urls import path

from . import views

app_name = 'core'

urlpatterns = [
    path('files/<int:attachment_id>/', views.download_attachment, name='attachment'),
    path('notifications/', views.notifications, name='notifications'),
    path('notifications/<int:pk>/', views.notification_open, name='notification_open'),
    path('notifications/read-all/', views.notifications_read_all, name='notifications_read_all'),
]
