from django.contrib import admin

from .models import (CareSettings, ChecklistItem, ChecklistTemplate, DailyNote, ExcretionLog, FluidLog, Handover,
                     HygieneLog, MealLog, TurningLog)


class LogAdmin(admin.ModelAdmin):
    list_display = ('patient', 'logged_at', 'logged_by', 'deleted_at')
    list_filter = ('patient',)
    date_hierarchy = 'logged_at'

    def get_queryset(self, request):
        return self.model.all_objects.all()


for m in (TurningLog, MealLog, FluidLog, ExcretionLog, HygieneLog, DailyNote):
    admin.site.register(m, LogAdmin)

for m in (CareSettings, ChecklistTemplate, ChecklistItem, Handover):
    admin.site.register(m)
