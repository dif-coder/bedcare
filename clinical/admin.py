from django.contrib import admin

from .models import (Medication, MedicationLog, MedicationSchedule, PressureWound, ProfessionalAlertRule, VitalSign,
                     WoundAssessment)

for m in (Medication, MedicationSchedule, MedicationLog, VitalSign, ProfessionalAlertRule, PressureWound,
          WoundAssessment):
    admin.site.register(m)
