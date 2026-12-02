from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import Attachment
from core.permissions import DAILY_CARE, LOG, get_patient_or_404
from core.utils import audit, notify_caregivers

from .forms import AppointmentForm, CancelForm, CompleteForm, RescheduleForm, lines
from .models import Appointment, AppointmentPrepItem
from .services import add_months, copy_appointment, mark_missed, save_prep_items, schedule_reminders


def _get(request, patient_id, pk, action):
    patient = get_patient_or_404(request.user, patient_id, action, request)
    appt = get_object_or_404(Appointment.objects.select_related('facility', 'doctor', 'companion'),
                             pk=pk, patient=patient)
    return patient, appt


@login_required
def appointment_list(request, patient_id):
    patient = get_patient_or_404(request.user, patient_id, DAILY_CARE, request)
    mark_missed(patient)
    now = timezone.now()
    qs = Appointment.objects.filter(patient=patient).select_related('facility')
    return render(request, 'appointments/list.html', {
        'patient': patient,
        'upcoming': qs.filter(status='scheduled', start_at__gte=now - timedelta(hours=12)),
        'past': qs.exclude(status='scheduled').order_by('-start_at')[:30],
    })


@login_required
def appointment_form(request, patient_id, pk=None):
    patient = get_patient_or_404(request.user, patient_id, LOG, request)
    appt = get_object_or_404(Appointment, pk=pk, patient=patient, status='scheduled') if pk else None
    form = AppointmentForm(request.POST or None, instance=appt, patient=patient)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.patient = patient
            if not obj.pk:
                obj.created_by = request.user
            obj.save()
            save_prep_items(obj, lines(form.cleaned_data['bring_items']), lines(form.cleaned_data['questions']))
            schedule_reminders(obj)
            audit(request, request.user, 'update' if pk else 'create', 'appointments', obj.id, patient=patient)
        messages.success(request, 'บันทึกนัดแล้ว ระบบจะเตือน 1 วัน และ 2 ชม. ก่อนนัด')
        return redirect('appointments:detail', patient.id, obj.id)
    return render(request, 'appointments/form.html', {'patient': patient, 'form': form, 'appt': appt})


@login_required
def appointment_detail(request, patient_id, pk):
    patient, appt = _get(request, patient_id, pk, DAILY_CARE)
    files = []
    if patient.access.can('files'):
        files = Attachment.objects.filter(owner_type='appointment', owner_id=appt.id, deleted_at__isnull=True)
    return render(request, 'appointments/detail.html', {
        'patient': patient, 'appt': appt, 'files': files,
        'bring': [i for i in appt.prep_items.all() if i.item_type == 'bring'],
        'questions': [i for i in appt.prep_items.all() if i.item_type == 'question'],
    })


@login_required
@require_POST
def prep_toggle(request, patient_id, pk, item_id):
    patient, appt = _get(request, patient_id, pk, LOG)
    item = get_object_or_404(AppointmentPrepItem, pk=item_id, appointment=appt)
    item.is_checked = not item.is_checked
    item.save(update_fields=['is_checked', 'updated_at'])
    if 'application/json' in request.headers.get('Accept', ''):
        return JsonResponse({'ok': True, 'checked': item.is_checked})
    return redirect('appointments:detail', patient.id, appt.id)


@login_required
def appointment_complete(request, patient_id, pk):
    patient, appt = _get(request, patient_id, pk, LOG)
    if appt.status not in ('scheduled', 'missed'):
        return redirect('appointments:detail', patient.id, appt.id)
    form = CompleteForm(request.POST or None, request.FILES or None, instance=appt)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            appt = form.save(commit=False)
            appt.status = Appointment.Status.COMPLETED
            appt.completed_at = timezone.now()
            appt.save()
            appt.reminders.filter(sent_at__isnull=True).delete()
            f = form.cleaned_data.get('attachment')
            if f:
                Attachment.objects.create(
                    patient=patient, uploaded_by=request.user, owner_type='appointment', owner_id=appt.id,
                    category=form.cleaned_data.get('attachment_category') or 'other', file=f,
                    original_name=f.name[:255], mime_type=f.content_type, size_bytes=f.size)
            next_start = form.cleaned_data.get('next_start_at')
            if not next_start and appt.repeat_every_months:
                next_start = add_months(appt.start_at, appt.repeat_every_months)
            new = copy_appointment(appt, next_start, request.user) if next_start else None
            audit(request, request.user, 'update', 'appointments', appt.id, patient=patient,
                  new_values={'status': 'completed'})
        msg = 'บันทึกผลแล้ว'
        if new:
            msg += f' · สร้างนัดครั้งถัดไป {timezone.localtime(new.start_at):%d/%m/%Y %H:%M} แล้ว'
        messages.success(request, msg)
        return redirect('appointments:detail', patient.id, (new or appt).id)
    return render(request, 'appointments/action.html', {
        'patient': patient, 'appt': appt, 'form': form, 'title': 'บันทึกผลหลังพบแพทย์', 'multipart': True,
        'hint': 'ถ้าแพทย์เปลี่ยนยา อย่าลืมอัปเดตตารางยาด้วย'})


@login_required
def appointment_cancel(request, patient_id, pk):
    patient, appt = _get(request, patient_id, pk, LOG)
    form = CancelForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        appt.status = Appointment.Status.CANCELLED
        appt.status_reason = form.cleaned_data['status_reason']
        appt.save(update_fields=['status', 'status_reason', 'updated_at'])
        appt.reminders.filter(sent_at__isnull=True).delete()
        notify_caregivers(patient, f'ยกเลิกนัด "{appt.title}" ({timezone.localtime(appt.start_at):%d/%m %H:%M}) '
                                   f'เหตุผล: {appt.status_reason}', 'appt_cancelled', exclude=request.user,
                          link_url=reverse('appointments:detail', args=[patient.id, appt.id]))
        audit(request, request.user, 'update', 'appointments', appt.id, patient=patient,
              new_values={'status': 'cancelled'})
        messages.info(request, 'ยกเลิกนัดแล้ว และแจ้งผู้ดูแลร่วมทุกคน')
        return redirect('appointments:list', patient.id)
    return render(request, 'appointments/action.html', {'patient': patient, 'appt': appt, 'form': form,
                                                        'title': 'ยกเลิกนัด', 'danger': True})


@login_required
def appointment_reschedule(request, patient_id, pk):
    patient, appt = _get(request, patient_id, pk, LOG)
    form = RescheduleForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            new = copy_appointment(appt, form.cleaned_data['new_start_at'], request.user)
            appt.status = Appointment.Status.RESCHEDULED
            appt.status_reason = form.cleaned_data['status_reason']
            appt.rescheduled_to = new
            appt.save(update_fields=['status', 'status_reason', 'rescheduled_to', 'updated_at'])
            appt.reminders.filter(sent_at__isnull=True).delete()
        notify_caregivers(patient, f'เลื่อนนัด "{appt.title}" เป็น {timezone.localtime(new.start_at):%d/%m %H:%M}',
                          'appt_rescheduled', exclude=request.user,
                          link_url=reverse('appointments:detail', args=[patient.id, new.id]))
        messages.success(request, 'เลื่อนนัดแล้ว และแจ้งผู้ดูแลร่วมทุกคน')
        return redirect('appointments:detail', patient.id, new.id)
    return render(request, 'appointments/action.html', {'patient': patient, 'appt': appt, 'form': form,
                                                        'title': 'เลื่อนนัด'})
