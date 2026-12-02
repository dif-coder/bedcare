from django.urls import path

from . import views

app_name = 'carelogs'

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('timeline/', views.timeline, name='timeline'),
    path('checklist/', views.checklist, name='checklist'),
    path('checklist/<int:item_id>/toggle/', views.checklist_toggle, name='checklist_toggle'),
    path('checklist/templates/<int:template_id>/remove/', views.checklist_template_remove,
         name='checklist_template_remove'),
    path('settings/', views.care_settings, name='settings'),
    path('log/<str:kind>/', views.log_create, name='log'),
    path('log/<str:kind>/<int:pk>/delete/', views.log_delete, name='log_delete'),
]
