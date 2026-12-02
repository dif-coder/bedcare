"""คำนวณสถานะเตือนตอนเปิดหน้าเว็บ (ใช้ได้แม้ host ไม่มีตัวตั้งเวลา)

ข้อความทุกข้อเป็นการ "แนะนำให้ปรึกษาแพทย์" ไม่วินิจฉัยโรค
"""

from datetime import timedelta

from django.db.models import Sum
from django.utils import timezone

from core.utils import humanize_delta, local_day_bounds

from .models import CareSettings, DailyNote, ExcretionLog, FluidLog, TurningLog

ROTATION = ['left', 'supine', 'right']
FORBIDDEN_WORDS = {
    'left': ['ห้ามตะแคงซ้าย'],
    'right': ['ห้ามตะแคงขวา'],
    'supine': ['ห้ามนอนหงาย'],
}


def care_settings_for(patient):
    obj, _ = CareSettings.objects.get_or_create(patient=patient)
    return obj


def suggest_next_position(patient, last):
    """แนะนำท่าถัดไป: วนซ้าย → หงาย → ขวา ไม่ซ้ำท่าเดิม และข้ามท่าที่เขียนว่าห้ามในข้อควรระวัง"""
    text = patient.care_precautions or ''
    allowed = [p for p in ROTATION if not any(w in text for w in FORBIDDEN_WORDS[p])] or ROTATION
    if last is None or last.position not in allowed:
        return allowed[0]
    return allowed[(allowed.index(last.position) + 1) % len(allowed)]


def in_active_window(cs, now_local):
    if not (cs.turn_active_start and cs.turn_active_end):
        return True
    t = now_local.time()
    start, end = cs.turn_active_start, cs.turn_active_end
    return start <= t <= end if start <= end else (t >= start or t <= end)


def turn_status(patient, cs, now=None):
    now = now or timezone.now()
    last = TurningLog.objects.filter(patient=patient).order_by('-logged_at').first()
    interval = timedelta(minutes=cs.turn_interval_min)
    warn_window = min(timedelta(minutes=30), interval / 4)
    status = {'last': last, 'interval_min': cs.turn_interval_min,
              'next_position': suggest_next_position(patient, last),
              'active': in_active_window(cs, timezone.localtime(now))}
    if last is None:
        status.update(level='red', due=None, text='ยังไม่มีบันทึกพลิกตัว')
        return status
    due = last.logged_at + interval
    remaining = due - now
    if not status['active']:
        level = 'paused'
    elif remaining <= timedelta(0):
        level = 'red'
    elif remaining <= warn_window:
        level = 'yellow'
    else:
        level = 'green'
    status.update(level=level, due=due, remaining=remaining,
                  text=(f'เลยเวลามา {humanize_delta(remaining)}' if remaining <= timedelta(0)
                        else f'อีก {humanize_delta(remaining)}'))
    return status


def fluid_today(patient):
    start, end = local_day_bounds()
    total = (FluidLog.objects.filter(patient=patient, logged_at__range=(start, end))
             .aggregate(s=Sum('volume_ml'))['s']) or 0
    return total


def dashboard_alerts(patient, cs, now=None):
    now = now or timezone.now()
    alerts = []

    turn = turn_status(patient, cs, now)
    if turn['level'] == 'red' and turn['active'] and turn['last']:
        alerts.append(('urgent', f'ถึงเวลาพลิกตัวแล้ว ({turn["text"]})'))

    last_urine = (ExcretionLog.objects.filter(patient=patient, excretion_type__in=['urine', 'both'])
                  .order_by('-logged_at').first())
    if last_urine and now - last_urine.logged_at > timedelta(hours=cs.alert_no_urine_hours):
        alerts.append(('warning', f'ไม่พบบันทึกปัสสาวะมา {humanize_delta(now - last_urine.logged_at)} '
                                  f'(เกณฑ์ {cs.alert_no_urine_hours} ชม.) ถ้าผู้ป่วยไม่ปัสสาวะจริง ควรปรึกษาแพทย์'))

    last_stool = (ExcretionLog.objects.filter(patient=patient, excretion_type__in=['stool', 'both'])
                  .order_by('-logged_at').first())
    if last_stool and now - last_stool.logged_at >= timedelta(days=cs.alert_no_stool_days):
        days = (now - last_stool.logged_at).days
        alerts.append(('warning', f'ไม่ได้ถ่ายอุจจาระมา {days} วัน ควรปรึกษาแพทย์หรือพยาบาล'))

    day_ago = now - timedelta(hours=24)
    if ExcretionLog.objects.filter(patient=patient, logged_at__gte=day_ago, abnormal_found=True).exists():
        alerts.append(('warning', 'มีบันทึกขับถ่ายผิดปกติใน 24 ชม. ที่ผ่านมา ควรปรึกษาแพทย์'))
    if ExcretionLog.objects.filter(patient=patient, logged_at__gte=day_ago, urine_color='bloody').exists():
        alerts.append(('urgent', 'พบปัสสาวะมีเลือดปน ควรปรึกษาแพทย์โดยเร็ว'))

    skin = TurningLog.objects.filter(patient=patient, logged_at__gte=day_ago).exclude(skin_status='normal')
    if skin.exists():
        alerts.append(('warning', 'พบผิวแดงหรือแผลตอนพลิกตัวใน 24 ชม. ควรลดแรงกดบริเวณนั้นและปรึกษาพยาบาล'))

    note = DailyNote.objects.filter(patient=patient, logged_at__gte=day_ago, pain_level__isnull=False).first()
    if note and note.pain_level >= cs.alert_pain_level:
        alerts.append(('warning', f'ระดับความปวด {note.pain_level}/10 ควรปรึกษาแพทย์'))
    return alerts
