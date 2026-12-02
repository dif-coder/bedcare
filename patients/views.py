import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import hash_token
from carelogs.models import CareSettings
from core.permissions import MANAGE, VIEW, get_patient_or_404, patients_for, user_is_usable
from core.utils import audit, notify_caregivers
from core.views import protected_file_response

from .forms import AcceptInviteForm, AllergyFormSet, ContactFormSet, InviteCaregiverForm, PatientForm
from .models import Invitation, Patient, PatientCaregiver, PatientCondition, PatientEquipment


def _save_related(form, patient, allergies, contacts):
    patient.conditions.all().delete()
    PatientCondition.objects.bulk_create(PatientCondition(patient=patient, name=n) for n in form.condition_names())
    patient.equipment.all().delete()
    PatientEquipment.objects.bulk_create(PatientEquipment(patient=patient, equipment=e)
                                         for e in form.cleaned_data.get('equipment') or [])
    allergies.instance = patient
    allergies.save()
    contacts.instance = patient
    contacts.save()
    if patient.allergies.exists() and patient.allergy_status != Patient.AllergyStatus.HAS:
        patient.allergy_status = Patient.AllergyStatus.HAS
        patient.save(update_fields=['allergy_status', 'updated_at'])


@login_required
def patient_list(request):
    links = (PatientCaregiver.objects.filter(user=request.user, removed_at__isnull=True, patient__status='active')
             .select_related('patient').order_by('patient__full_name'))
    return render(request, 'patients/list.html', {'links': links})


@login_required
def patient_create(request):
    if not user_is_usable(request.user) or request.user.is_professional:
        messages.error(request, 'บัญชีนี้เพิ่มผู้ป่วยไม่ได้')
        return redirect('home')
    form = PatientForm(request.POST or None, request.FILES or None)
    allergies = AllergyFormSet(request.POST or None, prefix='allergy')
    contacts = ContactFormSet(request.POST or None, prefix='contact')
    if request.method == 'POST' and form.is_valid() and allergies.is_valid() and contacts.is_valid():
        with transaction.atomic():
            patient = form.save(commit=False)
            patient.created_by = request.user
            patient.save()
            PatientCaregiver.objects.create(patient=patient, user=request.user, role='primary')
            CareSettings.objects.create(patient=patient)
            _save_related(form, patient, allergies, contacts)
            audit(request, request.user, 'create', 'patients', patient.id, patient=patient)
        messages.success(request, f'เพิ่ม {patient.full_name} แล้ว แนะนำให้ตั้งค่าการเตือนต่อ')
        return redirect('patients:detail', patient.id)
    return render(request, 'patients/form.html', {
        'form': form, 'allergies': allergies, 'contacts': contacts, 'is_create': True,
        'steps': [(1, 'ข้อมูลทั่วไป'), (2, 'สุขภาพ'), (3, 'แพทย์และผู้ติดต่อ'), (4, 'ตรวจสรุป')],
    })


@login_required
def patient_edit(request, pk):
    patient = get_patient_or_404(request.user, pk, MANAGE, request)
    form = PatientForm(request.POST or None, request.FILES or None, instance=patient)
    allergies = AllergyFormSet(request.POST or None, instance=patient, prefix='allergy')
    contacts = ContactFormSet(request.POST or None, instance=patient, prefix='contact')
    if request.method == 'POST' and form.is_valid() and allergies.is_valid() and contacts.is_valid():
        with transaction.atomic():
            changed = form.changed_data
            form.save()
            _save_related(form, patient, allergies, contacts)
            audit(request, request.user, 'update', 'patients', patient.id, patient=patient,
                  new_values={'changed': changed})
        messages.success(request, 'บันทึกข้อมูลผู้ป่วยแล้ว')
        return redirect('patients:detail', patient.id)
    return render(request, 'patients/form.html', {
        'form': form, 'allergies': allergies, 'contacts': contacts, 'patient': patient, 'is_create': False,
        'steps': [(1, 'ข้อมูลทั่วไป'), (2, 'สุขภาพ'), (3, 'แพทย์และผู้ติดต่อ'), (4, 'ตรวจสรุป')],
    })


@login_required
def patient_detail(request, pk):
    patient = get_patient_or_404(request.user, pk, VIEW, request)
    return render(request, 'patients/detail.html', {
        'patient': patient,
        'caregivers': patient.active_caregivers(),
        'contacts': patient.emergency_contacts.all(),
        'missing_settings': not hasattr(patient, 'care_settings'),
    })


@login_required
def emergency_card(request, pk):
    patient = get_patient_or_404(request.user, pk, VIEW, request)
    meds = []
    if patient.access.can('medications'):
        meds = patient.medications.filter(status='active')
    return render(request, 'patients/emergency.html', {'patient': patient, 'meds': meds,
                                                       'contacts': patient.emergency_contacts.all()})


@login_required
def patient_photo(request, pk):
    patient = get_patient_or_404(request.user, pk, VIEW)
    return protected_file_response(patient.photo)


@login_required
@require_POST
def patient_archive(request, pk):
    patient = get_patient_or_404(request.user, pk, MANAGE, request)
    patient.status = Patient.Status.ARCHIVED
    patient.archived_at = timezone.now()
    patient.save(update_fields=['status', 'archived_at', 'updated_at'])
    audit(request, request.user, 'update', 'patients', patient.id, patient=patient,
          new_values={'status': 'archived'})
    messages.info(request, f'เก็บถาวร {patient.full_name} แล้ว')
    return redirect('patients:list')


@login_required
def caregivers(request, pk):
    patient = get_patient_or_404(request.user, pk, MANAGE, request)
    form = InviteCaregiverForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        raw = secrets.token_urlsafe(24)
        inv = Invitation.objects.create(
            patient=patient, invited_by=request.user, invite_type=Invitation.Type.CAREGIVER,
            invitee_email=form.cleaned_data['invitee_email'], caregiver_role=form.cleaned_data['caregiver_role'],
            token_hash=hash_token(raw), expires_at=timezone.now() + timedelta(days=settings.INVITATION_DAYS))
        link = request.build_absolute_uri(reverse('patients:invite_accept', args=[raw]))
        if inv.invitee_email:
            send_mail(f'คำเชิญร่วมดูแล {patient.full_name} ใน BedCare',
                      f'คุณ{request.user.full_name} เชิญคุณร่วมดูแล {patient.full_name}\n\n'
                      f'กดลิงก์เพื่อตอบรับ (ใช้ได้ครั้งเดียว ภายใน {settings.INVITATION_DAYS} วัน)\n{link}\n',
                      None, [inv.invitee_email])
        request.session['new_invite_link'] = link
        audit(request, request.user, 'grant', 'invitations', inv.id, patient=patient,
              new_values={'role': inv.caregiver_role})
        return redirect('patients:caregivers', patient.id)

    pending = patient.invitations.filter(invite_type='caregiver', accepted_at__isnull=True,
                                         cancelled_at__isnull=True, expires_at__gt=timezone.now())
    return render(request, 'patients/caregivers.html', {
        'patient': patient, 'form': form, 'links': patient.active_caregivers(), 'pending': pending,
        'new_link': request.session.pop('new_invite_link', None),
    })


@login_required
@require_POST
def caregiver_remove(request, pk, link_id):
    patient = get_patient_or_404(request.user, pk, MANAGE, request)
    link = get_object_or_404(PatientCaregiver, pk=link_id, patient=patient, removed_at__isnull=True)
    if link.role == 'primary':
        messages.error(request, 'ถอดผู้ดูแลหลักไม่ได้')
    else:
        link.removed_at = timezone.now()
        link.save(update_fields=['removed_at', 'updated_at'])
        audit(request, request.user, 'revoke', 'patient_caregivers', link.id, patient=patient)
        messages.info(request, f'ถอดสิทธิ์ {link.user.full_name} แล้ว')
    return redirect('patients:caregivers', patient.id)


@login_required
@require_POST
def invitation_cancel(request, pk, inv_id):
    patient = get_patient_or_404(request.user, pk, MANAGE, request)
    inv = get_object_or_404(Invitation, pk=inv_id, patient=patient, accepted_at__isnull=True)
    inv.cancelled_at = timezone.now()
    inv.save(update_fields=['cancelled_at', 'updated_at'])
    messages.info(request, 'ยกเลิกคำเชิญแล้ว')
    return redirect('patients:caregivers', patient.id)


def invite_accept(request, token):
    inv = Invitation.objects.filter(token_hash=hash_token(token)).select_related('patient', 'invited_by').first()
    now = timezone.now()
    problem = None
    if (inv is None or inv.invite_type != 'caregiver' or inv.cancelled_at or inv.accepted_at
            or inv.patient.status != 'active'):
        problem = 'ลิงก์เชิญไม่ถูกต้อง ถูกยกเลิก หรือถูกใช้ไปแล้ว'
    elif inv.expires_at <= now:
        problem = 'ลิงก์เชิญหมดอายุแล้ว กรุณาขอลิงก์ใหม่จากผู้ดูแลหลัก'
    if problem:
        return render(request, 'patients/invite_accept.html', {'problem': problem}, status=400)

    if not request.user.is_authenticated:
        return render(request, 'patients/invite_accept.html', {'inv': inv, 'need_login': True})
    if not user_is_usable(request.user):
        return render(request, 'patients/invite_accept.html',
                      {'problem': 'กรุณายืนยันอีเมลของบัญชีก่อนตอบรับคำเชิญ'}, status=400)
    if inv.invitee_email and inv.invitee_email.lower() != request.user.email.lower():
        return render(request, 'patients/invite_accept.html', {
            'problem': 'คำเชิญนี้ส่งถึงอีเมลอื่น กรุณาเข้าสู่ระบบด้วยบัญชีที่ได้รับเชิญ'}, status=403)

    form = AcceptInviteForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        patient = inv.patient
        with transaction.atomic():
            link = PatientCaregiver.objects.filter(patient=patient, user=request.user).first()
            if link and link.removed_at is None:
                messages.info(request, 'คุณเป็นผู้ดูแลของผู้ป่วยคนนี้อยู่แล้ว')
                return redirect('carelogs:dashboard', patient.id)
            if link:
                link.role, link.removed_at, link.invited_by = inv.caregiver_role, None, inv.invited_by
                link.relationship = form.cleaned_data['relationship']
                link.save()
            else:
                try:
                    link = PatientCaregiver.objects.create(
                        patient=patient, user=request.user, role=inv.caregiver_role, invited_by=inv.invited_by,
                        relationship=form.cleaned_data['relationship'])
                except IntegrityError:
                    return redirect('carelogs:dashboard', patient.id)
            inv.accepted_by, inv.accepted_at = request.user, now
            inv.save(update_fields=['accepted_by', 'accepted_at', 'updated_at'])
            audit(request, request.user, 'grant', 'patient_caregivers', link.id, patient=patient,
                  new_values={'role': link.role, 'via': 'invitation'})
        notify_caregivers(patient, f'{request.user.full_name} ตอบรับคำเชิญร่วมดูแล {patient.full_name}',
                          'caregiver_joined', exclude=request.user,
                          link_url=reverse('patients:caregivers', args=[patient.id]))
        messages.success(request, f'คุณเป็นผู้ดูแลร่วมของ {patient.full_name} แล้ว')
        return redirect('carelogs:dashboard', patient.id)
    return render(request, 'patients/invite_accept.html', {'inv': inv, 'form': form})
