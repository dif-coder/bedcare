from datetime import timedelta

from django import forms
from django.utils import timezone

from .models import (CareSettings, ChecklistTemplate, DailyNote, ExcretionLog, FluidLog, HygieneLog, MealLog,
                     TurningLog)

DT_FORMAT = '%Y-%m-%dT%H:%M'


class LogForm(forms.ModelForm):
    """ฟอร์มแม่ของทุกบันทึก — logged_at ใส่ให้เป็นตอนนี้ แก้ย้อนหลังได้ แต่ห้ามเป็นอนาคต"""

    logged_at = forms.DateTimeField(label='เวลา', input_formats=[DT_FORMAT], required=False,
                                    widget=forms.DateTimeInput(attrs={'type': 'datetime-local'}, format=DT_FORMAT))

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound and not self.initial.get('logged_at'):
            self.initial['logged_at'] = timezone.localtime().strftime(DT_FORMAT)
        if 'note' in self.fields:
            self.fields['note'].widget = forms.TextInput(attrs={'placeholder': 'ไม่บังคับ'})

    def clean_logged_at(self):
        value = self.cleaned_data.get('logged_at') or timezone.now()
        if value > timezone.now() + timedelta(minutes=5):
            raise forms.ValidationError('เวลาต้องไม่เป็นอนาคต')
        if value < timezone.now() - timedelta(days=30):
            raise forms.ValidationError('บันทึกย้อนหลังได้ไม่เกิน 30 วัน')
        return value


class TurningForm(LogForm):
    class Meta:
        model = TurningLog
        fields = ['position', 'skin_status', 'logged_at', 'note']
        widgets = {'position': forms.RadioSelect, 'skin_status': forms.RadioSelect}


class FluidForm(LogForm):
    class Meta:
        model = FluidLog
        fields = ['volume_ml', 'logged_at', 'note']
        widgets = {'volume_ml': forms.NumberInput(attrs={'min': 1, 'max': 3000, 'step': 10, 'inputmode': 'numeric'})}


class MealForm(LogForm):
    issues = forms.MultipleChoiceField(label='ปัญหาระหว่างกิน', choices=MealLog.ISSUES, required=False,
                                       widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = MealLog
        fields = ['meal', 'feeding_method', 'menu', 'portion_eaten', 'tube_volume_ml', 'issues', 'logged_at', 'note']
        widgets = {'meal': forms.RadioSelect, 'feeding_method': forms.RadioSelect,
                   'portion_eaten': forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.is_bound:
            hour = timezone.localtime().hour
            self.initial.setdefault('meal', 'breakfast' if hour < 10 else 'lunch' if hour < 15 else 'dinner')


class ExcretionForm(LogForm):
    class Meta:
        model = ExcretionLog
        fields = ['excretion_type', 'method', 'urine_amount', 'urine_ml', 'urine_color', 'stool_type',
                  'abnormal_found', 'diaper_changed', 'logged_at', 'note']
        widgets = {'excretion_type': forms.RadioSelect, 'method': forms.RadioSelect,
                   'urine_amount': forms.RadioSelect, 'urine_color': forms.RadioSelect,
                   'stool_type': forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('urine_amount', 'urine_color', 'stool_type'):
            self.fields[name].choices = [c for c in self.fields[name].choices if c[0]]


class HygieneForm(LogForm):
    class Meta:
        model = HygieneLog
        fields = ['activity', 'logged_at', 'note']
        widgets = {'activity': forms.RadioSelect}


class DailyNoteForm(LogForm):
    symptoms_text = forms.CharField(label='อาการ (คั่นด้วย ,)', required=False, max_length=300,
                                    widget=forms.TextInput(attrs={'placeholder': 'เช่น ไข้, ไอ'}))

    class Meta:
        model = DailyNote
        fields = ['pain_level', 'mood', 'sleep', 'symptoms_text', 'logged_at', 'note']
        widgets = {'pain_level': forms.NumberInput(attrs={'type': 'range', 'min': 0, 'max': 10}),
                   'mood': forms.RadioSelect, 'sleep': forms.RadioSelect}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for name in ('mood', 'sleep'):
            self.fields[name].choices = [c for c in self.fields[name].choices if c[0]]

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.symptoms = [s.strip() for s in self.cleaned_data.get('symptoms_text', '').split(',') if s.strip()]
        if commit:
            obj.save()
        return obj


class CareSettingsForm(forms.ModelForm):
    class Meta:
        model = CareSettings
        fields = ['turn_interval_min', 'turn_active_start', 'turn_active_end', 'water_goal_ml',
                  'alert_no_urine_hours', 'alert_no_stool_days', 'alert_pain_level']
        widgets = {'turn_active_start': forms.TimeInput(attrs={'type': 'time'}),
                   'turn_active_end': forms.TimeInput(attrs={'type': 'time'})}
        help_texts = {'turn_active_start': 'เว้นว่างทั้งคู่ = นับตลอด 24 ชม.'}

    def clean(self):
        data = super().clean()
        if bool(data.get('turn_active_start')) != bool(data.get('turn_active_end')):
            raise forms.ValidationError('กรอกเวลาเริ่มและเวลาหยุดให้ครบทั้งคู่ หรือเว้นว่างทั้งคู่')
        return data


class ChecklistTemplateForm(forms.ModelForm):
    class Meta:
        model = ChecklistTemplate
        fields = ['title']
        labels = {'title': 'เพิ่มงานประจำวัน'}
        widgets = {'title': forms.TextInput(attrs={'placeholder': 'เช่น ให้ยาเช้า, ทำกายภาพ'})}
