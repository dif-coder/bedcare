from django import forms
from django.forms import inlineformset_factory
from django.utils import timezone

from .models import EmergencyContact, Patient, PatientAllergy, PatientCaregiver, PatientEquipment

COMMON_CONDITIONS = ['เบาหวาน', 'ความดันโลหิตสูง', 'โรคหัวใจ', 'โรคไต', 'โรคหลอดเลือดสมอง', 'สมองเสื่อม',
                     'มะเร็ง', 'ปอดอุดกั้นเรื้อรัง']

# จัดกลุ่มฟิลด์ตามขั้นของ Step form
STEP_FIELDS = {
    1: ['full_name', 'birth_date', 'gender', 'weight_kg', 'height_cm', 'photo', 'bedridden_cause',
        'dependency_level'],
    2: ['blood_type', 'conditions', 'conditions_other', 'allergy_status', 'diet_type', 'diet_restrictions',
        'equipment', 'care_precautions', 'preferences'],
    3: ['hospital_name', 'insurance_scheme', 'hn'],
}


class PatientForm(forms.ModelForm):
    conditions = forms.MultipleChoiceField(label='โรคประจำตัว', required=False,
                                           choices=[(c, c) for c in COMMON_CONDITIONS],
                                           widget=forms.CheckboxSelectMultiple)
    conditions_other = forms.CharField(label='โรคอื่น ๆ (คั่นด้วย ,)', required=False, max_length=300)
    equipment = forms.MultipleChoiceField(label='อุปกรณ์ที่ใช้', required=False,
                                          choices=PatientEquipment.Equipment.choices,
                                          widget=forms.CheckboxSelectMultiple)

    class Meta:
        model = Patient
        fields = [f for step in STEP_FIELDS.values() for f in step
                  if f not in ('conditions', 'conditions_other', 'equipment')]
        widgets = {
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'gender': forms.RadioSelect,
            'weight_kg': forms.NumberInput(attrs={'step': '0.1', 'min': 1, 'max': 300, 'inputmode': 'decimal'}),
            'height_cm': forms.NumberInput(attrs={'step': '0.1', 'min': 30, 'max': 250, 'inputmode': 'decimal'}),
            'photo': forms.FileInput(attrs={'accept': 'image/*'}),
            'allergy_status': forms.RadioSelect,
            'care_precautions': forms.Textarea(attrs={'rows': 2}),
            'preferences': forms.Textarea(attrs={'rows': 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['birth_date'].widget.attrs['max'] = timezone.localdate().isoformat()
        if self.instance.pk:
            names = list(self.instance.conditions.values_list('name', flat=True))
            self.initial['conditions'] = [n for n in names if n in COMMON_CONDITIONS]
            self.initial['conditions_other'] = ', '.join(n for n in names if n not in COMMON_CONDITIONS)
            self.initial['equipment'] = list(self.instance.equipment.values_list('equipment', flat=True))

    def clean_birth_date(self):
        d = self.cleaned_data['birth_date']
        if d > timezone.localdate():
            raise forms.ValidationError('วันเกิดต้องไม่เป็นวันในอนาคต')
        if d.year < 1900:
            raise forms.ValidationError('ปีเกิดไม่ถูกต้อง (ใช้ปี ค.ศ.)')
        return d

    def condition_names(self):
        names = list(self.cleaned_data.get('conditions') or [])
        for extra in (self.cleaned_data.get('conditions_other') or '').split(','):
            extra = extra.strip()
            if extra and extra not in names:
                names.append(extra[:100])
        return names

    @property
    def step1(self):
        return [self[name] for name in STEP_FIELDS[1]]

    @property
    def step2(self):
        return [self[name] for name in STEP_FIELDS[2]]

    @property
    def step3(self):
        return [self[name] for name in STEP_FIELDS[3]]


AllergyFormSet = inlineformset_factory(
    Patient, PatientAllergy, fields=('allergy_type', 'allergen', 'reaction'), extra=2, can_delete=True,
    labels={'allergen': 'สิ่งที่แพ้'})

ContactFormSet = inlineformset_factory(
    Patient, EmergencyContact, fields=('name', 'relationship', 'phone', 'call_order'), extra=2,
    can_delete=True,
    widgets={'phone': forms.TextInput(attrs={'inputmode': 'numeric', 'pattern': r'0\d{9}', 'maxlength': 10}),
             'call_order': forms.NumberInput(attrs={'min': 1, 'max': 9})})


class InviteCaregiverForm(forms.Form):
    caregiver_role = forms.ChoiceField(label='สิทธิ์', widget=forms.RadioSelect, initial='co_edit', choices=[
        ('co_edit', 'บันทึกได้ (ช่วยดูแลจริง)'), ('co_view', 'ดูอย่างเดียว (ญาติที่ติดตามอาการ)')])
    invitee_email = forms.EmailField(label='อีเมลผู้รับเชิญ (ไม่บังคับ)', required=False,
                                     help_text='เว้นว่างได้ แล้วส่งลิงก์ให้เองทาง LINE')


class AcceptInviteForm(forms.Form):
    relationship = forms.ChoiceField(label='คุณเกี่ยวข้องกับผู้ป่วยอย่างไร', required=False,
                                     choices=[('', '— ไม่ระบุ —')] + PatientCaregiver.Relationship.choices)
