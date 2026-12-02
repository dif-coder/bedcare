import calendar
from datetime import timedelta

from django.utils import timezone

from .models import Appointment, AppointmentPrepItem, AppointmentReminder

REMINDER_OFFSETS = [timedelta(days=1), timedelta(hours=2)]
MISSED_AFTER = timedelta(hours=12)


def add_months(dt, months):
    month = dt.month - 1 + months
    year = dt.year + month // 12
    month = month % 12 + 1
    day = min(dt.day, calendar.monthrange(year, month)[1])
    return dt.replace(year=year, month=month, day=day)


def schedule_reminders(appt):
    """สร้างคิวแจ้งเตือน 1 วัน และ 2 ชม. ก่อนนัด (ลบคิวเก่าที่ยังไม่ส่ง)"""
    appt.reminders.filter(sent_at__isnull=True).delete()
    now = timezone.now()
    AppointmentReminder.objects.bulk_create(
        AppointmentReminder(appointment=appt, remind_at=appt.start_at - off)
        for off in REMINDER_OFFSETS if appt.start_at - off > now)


def save_prep_items(appt, bring, questions):
    appt.prep_items.all().delete()
    AppointmentPrepItem.objects.bulk_create(
        [AppointmentPrepItem(appointment=appt, item_type='bring', text=t) for t in bring] +
        [AppointmentPrepItem(appointment=appt, item_type='question', text=t) for t in questions])


def copy_appointment(appt, start_at, user):
    """สร้างนัดใหม่จากนัดเดิม (ใช้ตอนเลื่อนนัด และนัดซ้ำ)"""
    new = Appointment.objects.create(
        patient=appt.patient, created_by=user, title=appt.title, appt_type=appt.appt_type, start_at=start_at,
        duration_min=appt.duration_min, facility=appt.facility, doctor=appt.doctor, reason=appt.reason,
        fasting_note=appt.fasting_note, companion=appt.companion, transport=appt.transport,
        needs_wheelchair=appt.needs_wheelchair, repeat_every_months=appt.repeat_every_months)
    AppointmentPrepItem.objects.bulk_create(
        AppointmentPrepItem(appointment=new, item_type=i.item_type, text=i.text) for i in appt.prep_items.all())
    schedule_reminders(new)
    return new


def mark_missed(patient=None):
    """นัดที่เลยเวลาเกิน 12 ชม. แต่ยังไม่บันทึกผล → missed (ใช้ทั้งตอนเปิดหน้าและใน cron)"""
    qs = Appointment.objects.filter(status='scheduled', start_at__lt=timezone.now() - MISSED_AFTER)
    if patient is not None:
        qs = qs.filter(patient=patient)
    missed = list(qs.select_related('patient'))
    qs.update(status='missed', updated_at=timezone.now())
    return missed
