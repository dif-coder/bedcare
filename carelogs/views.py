from datetime import datetime, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.permissions import DAILY_CARE, LOG, MANAGE, get_patient_or_404
from core.utils import audit, local_day_bounds

from .forms import (CareSettingsForm, ChecklistTemplateForm, DailyNoteForm, ExcretionForm, FluidForm,
                    HygieneForm, MealForm, TurningForm)
from .models import (ChecklistItem, ChecklistTemplate, DailyNote, ExcretionLog, FluidLog, HygieneLog, MealLog,
                     TurningLog)
from .services import care_settings_for, dashboard_alerts, fluid_today, turn_status

LOG_KINDS = {
    'turn': (TurningForm, TurningLog, 'พลิกตัว'),
    'fluid': (FluidForm, FluidLog, 'ดื่มน้ำ'),
    'meal': (MealForm, MealLog, 'อาหาร'),
    'excretion': (ExcretionForm, ExcretionLog, 'ขับถ่าย'),
    'hygiene': (HygieneForm, HygieneLog, 'ความสะอาด'),
    'note': (DailyNoteForm, DailyNote, 'หมายเหตุประจำวัน'),
}
KIND_OF_MODEL = {model: kind for kind, (_, model, _) in LOG_KINDS.items()}


def wants_json(request):
    return 'application/json' in request.headers.get('Accept', '')


def describe(obj):
    """ข้อความสั้นสำหรับ Timeline"""
    if isinstance(obj, TurningLog):
        text = obj.get_position_display()
        if obj.skin_status != 'normal':
            text += f' · {obj.get_skin_status_display()}'
        return text
    if isinstance(obj, FluidLog):
        return f'ดื่มน้ำ {obj.volume_ml} มล.'
    if isinstance(obj, MealLog):
        text = f'{obj.get_meal_display()} ({obj.get_feeding_method_display()}) กินได้ {obj.portion_eaten}%'
        if obj.menu:
            text += f' · {obj.menu}'
        if obj.issues:
            text += f' · {obj.issues_display()}'
        return text
    if isinstance(obj, ExcretionLog):
        parts = [obj.get_excretion_type_display(), obj.get_method_display()]
        if obj.urine_color:
            parts.append(f'สี{obj.get_urine_color_display()}')
        if obj.stool_type:
            parts.append(obj.get_stool_type_display())
        if obj.abnormal_found:
            parts.append('⚠ ผิดปกติ')
        return ' · '.join(parts)
    if isinstance(obj, HygieneLog):
        return obj.get_activity_display()
    if isinstance(obj, DailyNote):
        parts = []
        if obj.pain_level is not None:
            parts.append(f'ปวด {obj.pain_level}/10')
        if obj.mood:
            parts.append(obj.get_mood_display())
        if obj.sleep:
            parts.append(obj.get_sleep_display())
        if obj.symptoms:
            parts.append(', '.join(obj.symptoms))
        return ' · '.join(parts) or 'หมายเหตุ'
    return str(obj)


def timeline_items(patient, start, end, limit=None):
    items = []
    for kind, (_, model, label) in LOG_KINDS.items():
        qs = model.objects.filter(patient=patient, logged_at__range=(start, end)).select_related('logged_by')
        for obj in qs:
            items.append({'kind': kind, 'label': label, 'obj': obj, 'text': describe(obj), 'at': obj.logged_at})
    items.sort(key=lambda i: i['at'], reverse=True)
    return items[:limit] if limit else items


@login_required
def dashboard(request, patient_id):
    patient = get_patient_or_404(request.user, patient_id, DAILY_CARE, request)
    cs = care_settings_for(patient)
    now = timezone.now()
    fluid_total = fluid_today(patient)
    start, end = local_day_bounds()

    from appointments.models import Appointment
    next_appt = (Appointment.objects.filter(patient=patient, status='scheduled', start_at__gte=now)
                 .select_related('facility').order_by('start_at').first())
    templates = patient.checklist_templates.filter(is_active=True).count()
    done = ChecklistItem.objects.filter(patient=patient, care_date=timezone.localdate(),
                                        done_at__isnull=False, template__is_active=True).count()
    from communication.models import Recommendation
    pinned = Recommendation.objects.filter(patient=patient).exclude(
        effective_until__lt=timezone.localdate()).order_by('-created_at')[:3]

    return render(request, 'carelogs/dashboard.html', {
        'patient': patient, 'cs': cs,
        'turn': turn_status(patient, cs, now),
        'fluid_total': fluid_total,
        'fluid_quick': [100, 200, 250],
        'fluid_pct': min(100, round(fluid_total * 100 / cs.water_goal_ml)) if cs.water_goal_ml else None,
        'alerts': dashboard_alerts(patient, cs, now),
        'next_appt': next_appt,
        'recent': timeline_items(patient, start, end, limit=6),
        'checklist_total': templates, 'checklist_done': done,
        'pinned': pinned,
        'hygiene_choices': HygieneLog.Activity.choices,
    })


@login_required
def log_create(request, patient_id, kind):
    if kind not in LOG_KINDS:
        raise Http404
    patient = get_patient_or_404(request.user, patient_id, LOG, request)
    form_class, model, label = LOG_KINDS[kind]
    initial = {}
    if kind == 'turn' and request.method == 'GET':
        initial['position'] = turn_status(patient, care_settings_for(patient))['next_position']
    form = form_class(request.POST or None, initial=initial)

    if request.method == 'POST':
        if form.is_valid():
            obj = form.save(commit=False)
            obj.patient = patient
            obj.logged_by = request.user
            obj.save()
            message = f'บันทึก{label}แล้ว'
            if kind == 'turn' and obj.skin_status != 'normal':
                message += ' · พบผิวแดง/แผล ควรลดแรงกดบริเวณนั้นและปรึกษาพยาบาล'
                messages.warning(request, message)
            if wants_json(request):
                return JsonResponse({'ok': True, 'message': message, 'fluid_total': fluid_today(patient)})
            if not (kind == 'turn' and obj.skin_status != 'normal'):
                messages.success(request, message)
            return redirect('carelogs:dashboard', patient.id)
        if wants_json(request):
            return JsonResponse({'ok': False, 'errors': form.errors}, status=400)

    return render(request, 'carelogs/log_form.html', {'patient': patient, 'form': form, 'label': label,
                                                      'kind': kind})


@login_required
@require_POST
def log_delete(request, patient_id, kind, pk):
    if kind not in LOG_KINDS:
        raise Http404
    patient = get_patient_or_404(request.user, patient_id, LOG, request)
    _, model, label = LOG_KINDS[kind]
    obj = get_object_or_404(model, pk=pk, patient=patient)
    obj.soft_delete()
    audit(request, request.user, 'delete', model._meta.db_table, obj.id, patient=patient)
    messages.info(request, f'ลบบันทึก{label}แล้ว')
    day = timezone.localtime(obj.logged_at).date().isoformat()
    return redirect(f"{reverse('carelogs:timeline', args=[patient.id])}?date={day}")


@login_required
def timeline(request, patient_id):
    patient = get_patient_or_404(request.user, patient_id, DAILY_CARE, request)
    try:
        day = datetime.strptime(request.GET.get('date', ''), '%Y-%m-%d').date()
    except ValueError:
        day = timezone.localdate()
    start, end = local_day_bounds(day)
    items = timeline_items(patient, start, end)
    fluid_total = sum(i['obj'].volume_ml for i in items if i['kind'] == 'fluid')
    return render(request, 'carelogs/timeline.html', {
        'patient': patient, 'items': items, 'day': day, 'fluid_total': fluid_total,
        'prev_day': day - timedelta(days=1),
        'next_day': day + timedelta(days=1) if day < timezone.localdate() else None,
    })


@login_required
def checklist(request, patient_id):
    patient = get_patient_or_404(request.user, patient_id, DAILY_CARE, request)
    today = timezone.localdate()
    form = ChecklistTemplateForm(request.POST or None)
    if request.method == 'POST':
        if not patient.access.can_log:
            raise Http404
        if form.is_valid():
            t = form.save(commit=False)
            t.patient = patient
            t.sort_order = patient.checklist_templates.count()
            t.save()
            messages.success(request, 'เพิ่มงานประจำแล้ว')
            return redirect('carelogs:checklist', patient.id)

    # สร้างรายการของวันนี้เมื่อมีคนเปิดหน้าครั้งแรก
    for t in patient.checklist_templates.filter(is_active=True):
        ChecklistItem.objects.get_or_create(template=t, care_date=today, defaults={'patient': patient})
    items = (ChecklistItem.objects.filter(patient=patient, care_date=today, template__is_active=True)
             .select_related('template', 'done_by'))
    return render(request, 'carelogs/checklist.html', {'patient': patient, 'items': items, 'form': form,
                                                       'today': today})


@login_required
@require_POST
def checklist_toggle(request, patient_id, item_id):
    patient = get_patient_or_404(request.user, patient_id, LOG, request)
    item = get_object_or_404(ChecklistItem, pk=item_id, patient=patient)
    if item.done_at:
        item.done_at, item.done_by = None, None
    else:
        item.done_at, item.done_by = timezone.now(), request.user
    item.save(update_fields=['done_at', 'done_by', 'updated_at'])
    if wants_json(request):
        return JsonResponse({'ok': True, 'done': bool(item.done_at),
                             'by': item.done_by.get_short_name() if item.done_by else '',
                             'at': timezone.localtime(item.done_at).strftime('%H:%M') if item.done_at else ''})
    return redirect('carelogs:checklist', patient.id)


@login_required
@require_POST
def checklist_template_remove(request, patient_id, template_id):
    patient = get_patient_or_404(request.user, patient_id, LOG, request)
    t = get_object_or_404(ChecklistTemplate, pk=template_id, patient=patient)
    t.is_active = False
    t.save(update_fields=['is_active', 'updated_at'])
    messages.info(request, f'นำ "{t.title}" ออกจากงานประจำแล้ว')
    return redirect('carelogs:checklist', patient.id)


@login_required
def care_settings(request, patient_id):
    patient = get_patient_or_404(request.user, patient_id, MANAGE, request)
    cs = care_settings_for(patient)
    form = CareSettingsForm(request.POST or None, instance=cs)
    if request.method == 'POST' and form.is_valid():
        form.save()
        audit(request, request.user, 'update', 'care_settings', patient.id, patient=patient,
              new_values={f: str(form.cleaned_data[f]) for f in form.changed_data})
        messages.success(request, 'บันทึกการตั้งค่าแล้ว')
        return redirect('carelogs:dashboard', patient.id)
    return render(request, 'carelogs/settings.html', {'patient': patient, 'form': form})
