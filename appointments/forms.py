from datetime import timedelta

from django import forms
from django.utils import timezone

from carelogs.forms import DT_FORMAT

from .models import Appointment, Doctor, Facility

ALLOWED_UPLOADS = {'image/jpeg', 'image/png', 'image/webp', 'image/heic', 'application/pdf'}
MAX_UPLOAD = 5 * 1024 * 1024


def lines(text):
    return [line.strip()[:255] for line in (text or '').splitlines() if line.strip()]


class AppointmentForm(forms.ModelForm):
    start_at = forms.DateTimeField(label='วันเวลานัด', input_formats=[DT_FORMAT],
                                   widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format=DT_FORMAT))
    new_facility = forms.CharField(label='หรือพิมพ์ชื่อสถานพยาบาลใหม่', required=False, max_length=150)
    new_facility_department = forms.CharField(label='แผนก / ตึก', required=False, max_length=100)
    new_facility_phone = forms.CharField(label='เบอร์โทรโรงพยาบาล', required=False, max_length=20)
    new_doctor = forms.CharField(label='หรือพิมพ์ชื่อแพทย์ใหม่', required=False, max_length=150)
    bring_items = forms.CharField(label='สิ่งที่ต้องนำไป (บรรทัดละ 1 อย่าง)', required=False,
                                  widget=forms.Textarea(attrs={'rows': 3, 'placeholder': 'บัตรประชาชน\nสมุดนัด\nยาที่ทานอยู่'}))
    questions = forms.CharField(label='คำถามที่อยากถามแพทย์ (บรรทัดละ 1 ข้อ)', required=False,
                                widget=forms.Textarea(attrs={'rows': 3}))
    confirm_overlap = forms.BooleanField(label='ยืนยันใช้เวลานี้ แม้จะชนกับนัดอื่น', required=False)

    class Meta:
        model = Appointment
        fields = ['title', 'appt_type', 'start_at', 'duration_min', 'facility', 'doctor', 'reason',
                  'fasting_note', 'companion', 'transport', 'needs_wheelchair', 'repeat_every_months']
        widgets = {'reason': forms.TextInput()}

    def __init__(self, *args, patient=None, **kwargs):
        self.patient = patient
        super().__init__(*args, **kwargs)
        self.fields['facility'].queryset = Facility.objects.filter(patient=patient)
        self.fields['facility'].required = False
        self.fields['doctor'].queryset = Doctor.objects.filter(patient=patient)
        caregiver_ids = patient.active_caregivers().values_list('user_id', flat=True)
        from accounts.models import User
        self.fields['companion'].queryset = User.objects.filter(id__in=caregiver_ids)
        self.fields['companion'].label_from_instance = lambda u: u.full_name
        self.overlaps = []
        if self.instance.pk:
            items = self.instance.prep_items.all()
            self.initial['bring_items'] = '\n'.join(i.text for i in items if i.item_type == 'bring')
            self.initial['questions'] = '\n'.join(i.text for i in items if i.item_type == 'question')

    def clean(self):
        data = super().clean()
        if not data.get('facility') and not data.get('new_facility'):
            self.add_error('facility', 'เลือกสถานพยาบาล หรือพิมพ์ชื่อใหม่')
        start = data.get('start_at')
        if start and not self.instance.pk and start < timezone.now() - timedelta(hours=1):
            self.add_error('start_at', 'วันเวลานัดผ่านไปแล้ว')
        if start and self.patient:
            window = timedelta(minutes=max(data.get('duration_min') or 60, 60))
            qs = Appointment.objects.filter(patient=self.patient, status='scheduled',
                                            start_at__gt=start - window, start_at__lt=start + window)
            if self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            self.overlaps = list(qs)
            if self.overlaps and not data.get('confirm_overlap'):
                names = ', '.join(f'{a.title} {timezone.localtime(a.start_at):%H:%M}' for a in self.overlaps)
                self.add_error('start_at', f'เวลาชนกับนัดอื่น: {names} — เลือกเวลาใหม่ หรือติ๊กยืนยันด้านล่าง')
        return data

    def save(self, commit=True):
        appt = super().save(commit=False)
        data = self.cleaned_data
        if data.get('new_facility'):
            appt.facility = Facility.objects.create(
                patient=self.patient, name=data['new_facility'], department=data.get('new_facility_department', ''),
                phone=data.get('new_facility_phone', ''))
        if data.get('new_doctor'):
            appt.doctor = Doctor.objects.create(patient=self.patient, name=data['new_doctor'], facility=appt.facility)
        if commit:
            appt.save()
        return appt


class CompleteForm(forms.ModelForm):
    attachment = forms.FileField(label='แนบใบนัด / ใบสั่งยา / ผลตรวจ (ไม่บังคับ)', required=False,
                                 widget=forms.FileInput(attrs={'accept': 'image/*,application/pdf'}))
    attachment_category = forms.ChoiceField(label='ประเภทไฟล์', required=False, choices=[
        ('appointment_slip', 'ใบนัด'), ('prescription', 'ใบสั่งยา'), ('lab_result', 'ผลตรวจ'), ('other', 'อื่น ๆ')])
    next_start_at = forms.DateTimeField(label='นัดครั้งถัดไป (ถ้ามี)', required=False, input_formats=[DT_FORMAT],
                                        widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format=DT_FORMAT))

    class Meta:
        model = Appointment
        fields = ['result_summary']
        widgets = {'result_summary': forms.Textarea(attrs={'rows': 4, 'placeholder': 'สรุปสิ่งที่แพทย์บอก'})}

    def clean_attachment(self):
        f = self.cleaned_data.get('attachment')
        if f:
            if f.size > MAX_UPLOAD:
                raise forms.ValidationError('ไฟล์ใหญ่เกิน 5 MB')
            if getattr(f, 'content_type', '') not in ALLOWED_UPLOADS:
                raise forms.ValidationError('รองรับเฉพาะรูปภาพหรือ PDF')
        return f


class CancelForm(forms.Form):
    status_reason = forms.CharField(label='เหตุผลที่ยกเลิก', max_length=255)


class RescheduleForm(forms.Form):
    new_start_at = forms.DateTimeField(label='วันเวลานัดใหม่', input_formats=[DT_FORMAT],
                                       widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format=DT_FORMAT))
    status_reason = forms.CharField(label='เหตุผลที่เลื่อน', max_length=255, required=False)

    def clean_new_start_at(self):
        v = self.cleaned_data['new_start_at']
        if v < timezone.now():
            raise forms.ValidationError('วันเวลานัดใหม่ต้องอยู่ในอนาคต')
        return v
