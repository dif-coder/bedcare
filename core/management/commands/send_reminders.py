"""ส่งแจ้งเตือนนัดหมอที่ถึงเวลา และตั้งนัดที่เลยเวลาเป็น missed

รัน:  python manage.py send_reminders
ตั้งเป็น Scheduled task รายชั่วโมงบน host ที่รองรับ หรือสาธิตด้วยการรันเองใน console
"""

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand
from django.urls import reverse
from django.utils import timezone

from appointments.models import AppointmentReminder
from appointments.services import mark_missed
from core.utils import notify_caregivers


class Command(BaseCommand):
    help = 'ส่งแจ้งเตือนนัดหมอที่ถึงเวลา และตั้งนัดที่เลยเวลาเป็น missed'

    def add_arguments(self, parser):
        parser.add_argument('--email', action='store_true', help='ส่งอีเมลถึงผู้ดูแลด้วย')

    def handle(self, *args, **opts):
        now = timezone.now()
        due = (AppointmentReminder.objects
               .filter(remind_at__lte=now, sent_at__isnull=True, appointment__status='scheduled',
                       appointment__deleted_at__isnull=True)
               .select_related('appointment__patient', 'appointment__facility'))
        sent = 0
        for r in due:
            a = r.appointment
            when = timezone.localtime(a.start_at)
            msg = f'นัด "{a.title}" {when:%d/%m %H:%M} น. ที่ {a.facility.name}'
            if a.fasting_note:
                msg += f' · {a.fasting_note}'
            link = reverse('appointments:detail', args=[a.patient_id, a.id])
            notify_caregivers(a.patient, msg, 'appt_reminder', severity='info', link_url=link)
            if opts['email']:
                emails = [c.user.email for c in a.patient.active_caregivers()]
                send_mail(f'เตือนนัด: {a.title}', f'{msg}\n\n{settings.SITE_URL}{link}', None, emails,
                          fail_silently=True)
            r.sent_at = now
            r.save(update_fields=['sent_at', 'updated_at'])
            sent += 1

        missed = mark_missed()
        for a in missed:
            notify_caregivers(a.patient, f'นัด "{a.title}" เลยเวลาแล้วแต่ยังไม่บันทึกผล', 'appt_missed',
                              severity='warning', link_url=reverse('appointments:detail', args=[a.patient_id, a.id]))
        self.stdout.write(self.style.SUCCESS(f'ส่งแจ้งเตือน {sent} รายการ · ตั้ง missed {len(missed)} นัด'))
