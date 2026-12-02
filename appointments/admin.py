from django.contrib import admin

from .models import Appointment, AppointmentPrepItem, AppointmentReminder, Doctor, Facility


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('title', 'patient', 'start_at', 'appt_type', 'status')
    list_filter = ('status', 'appt_type')
    date_hierarchy = 'start_at'

    def get_queryset(self, request):
        return Appointment.all_objects.all()


for m in (Facility, Doctor, AppointmentPrepItem, AppointmentReminder):
    admin.site.register(m)
