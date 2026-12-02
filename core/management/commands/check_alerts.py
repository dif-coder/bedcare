"""ตรวจกฎความผิดปกติของผู้ป่วยทุกคน แล้วสร้างแจ้งเตือนในกล่องกระดิ่ง (ไม่ซ้ำภายใน 3 ชม.)

รัน:  python manage.py check_alerts
"""

from datetime import timedelta

from django.core.management.base import BaseCommand
from django.urls import reverse
from django.utils import timezone

from carelogs.services import care_settings_for, dashboard_alerts
from core.models import Notification
from core.utils import notify
from patients.models import Patient

DEDUPE = timedelta(hours=3)


class Command(BaseCommand):
    help = 'ตรวจกฎเตือน (พลิกตัว ปัสสาวะ ขับถ่าย ผิวหนัง ความปวด) แล้วสร้าง notifications'

    def handle(self, *args, **opts):
        now = timezone.now()
        created = 0
        for patient in Patient.objects.filter(status='active'):
            alerts = dashboard_alerts(patient, care_settings_for(patient), now)
            users = [c.user for c in patient.active_caregivers()]
            for level, text in alerts:
                for user in users:
                    exists = Notification.objects.filter(user=user, patient=patient, message=text[:255],
                                                         created_at__gte=now - DEDUPE).exists()
                    if not exists:
                        notify([user], text, 'care_alert', patient=patient,
                               severity='urgent' if level == 'urgent' else 'warning',
                               link_url=reverse('carelogs:dashboard', args=[patient.id]))
                        created += 1
        self.stdout.write(self.style.SUCCESS(f'สร้างแจ้งเตือน {created} รายการ'))
