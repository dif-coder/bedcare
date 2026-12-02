from datetime import datetime, time

from django.utils import timezone

from .models import AuditLog, Notification


def client_ip(request):
    if request is None:
        return None
    forwarded = request.META.get('HTTP_X_FORWARDED_FOR')
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.META.get('REMOTE_ADDR')


def audit(request, user, action, table_name, record_id=None, patient=None, old_values=None, new_values=None):
    return AuditLog.objects.create(
        user=user, patient=patient, action=action, table_name=table_name, record_id=record_id,
        old_values=old_values, new_values=new_values, ip_address=client_ip(request),
    )


def notify(users, message, type_, patient=None, severity='info', link_url=''):
    Notification.objects.bulk_create([
        Notification(user=u, patient=patient, type=type_, severity=severity, message=message[:255],
                     link_url=link_url)
        for u in users
    ])


def notify_caregivers(patient, message, type_, exclude=None, severity='info', link_url=''):
    users = [link.user for link in patient.active_caregivers() if link.user != exclude]
    notify(users, message, type_, patient=patient, severity=severity, link_url=link_url)


def local_day_bounds(day=None):
    """ช่วงเวลา 00:00–24:00 ของวัน (เวลาไทย) เป็น datetime ที่มี timezone"""
    tz = timezone.get_current_timezone()
    day = day or timezone.localdate()
    start = timezone.make_aware(datetime.combine(day, time.min), tz)
    end = timezone.make_aware(datetime.combine(day, time.max), tz)
    return start, end


def humanize_delta(delta):
    """timedelta → '2 ชม. 15 นาที'"""
    minutes = int(abs(delta.total_seconds()) // 60)
    days, rem = divmod(minutes, 60 * 24)
    hours, mins = divmod(rem, 60)
    parts = []
    if days:
        parts.append(f'{days} วัน')
    if hours:
        parts.append(f'{hours} ชม.')
    if mins or not parts:
        parts.append(f'{mins} นาที')
    return ' '.join(parts)
