from django.contrib import admin
from django.urls import include, path

from core import views as core_views

admin.site.site_header = 'BedCare Admin'
admin.site.site_title = 'BedCare Admin'

urlpatterns = [
    path('', core_views.home, name='home'),
    path('accounts/', include('accounts.urls')),
    path('patients/', include('patients.urls')),
    path('patients/<int:patient_id>/care/', include('carelogs.urls')),
    path('patients/<int:patient_id>/appointments/', include('appointments.urls')),
    path('', include('core.urls')),
    path('admin/', admin.site.urls),
]
