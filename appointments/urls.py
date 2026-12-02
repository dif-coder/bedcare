from django.urls import path

from . import views

app_name = 'appointments'

urlpatterns = [
    path('', views.appointment_list, name='list'),
    path('new/', views.appointment_form, name='create'),
    path('<int:pk>/', views.appointment_detail, name='detail'),
    path('<int:pk>/edit/', views.appointment_form, name='edit'),
    path('<int:pk>/complete/', views.appointment_complete, name='complete'),
    path('<int:pk>/cancel/', views.appointment_cancel, name='cancel'),
    path('<int:pk>/reschedule/', views.appointment_reschedule, name='reschedule'),
    path('<int:pk>/prep/<int:item_id>/toggle/', views.prep_toggle, name='prep_toggle'),
]
