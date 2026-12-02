from django.urls import path

from . import views

app_name = 'patients'

urlpatterns = [
    path('', views.patient_list, name='list'),
    path('new/', views.patient_create, name='create'),
    path('invite/<str:token>/', views.invite_accept, name='invite_accept'),
    path('<int:pk>/', views.patient_detail, name='detail'),
    path('<int:pk>/edit/', views.patient_edit, name='edit'),
    path('<int:pk>/photo/', views.patient_photo, name='photo'),
    path('<int:pk>/emergency/', views.emergency_card, name='emergency'),
    path('<int:pk>/archive/', views.patient_archive, name='archive'),
    path('<int:pk>/caregivers/', views.caregivers, name='caregivers'),
    path('<int:pk>/caregivers/<int:link_id>/remove/', views.caregiver_remove, name='caregiver_remove'),
    path('<int:pk>/invitations/<int:inv_id>/cancel/', views.invitation_cancel, name='invitation_cancel'),
]
