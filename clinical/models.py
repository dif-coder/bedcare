"""กลุ่ม 7: ยา สัญญาณชีพ และแผลกดทับ
ค่าทางการแพทย์ทุกค่าผู้ใช้กรอกตามที่แพทย์หรือพยาบาลบอก ระบบไม่คำนวณหรือแนะนำขนาดยาเอง"""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator as Max
from django.core.validators import MinValueValidator as Min
from django.db import models

from core.models import PatientLogBase, SoftDeleteModel, TimeStampedModel

User = settings.AUTH_USER_MODEL


class Medication(SoftDeleteModel):
    class Form(models.TextChoices):
        TABLET = 'tablet', 'เม็ด'
        CAPSULE = 'capsule', 'แคปซูล'
        LIQUID = 'liquid', 'น้ำ'
        INJECTION = 'injection', 'ฉีด'
        TOPICAL = 'topical', 'ทา'
        INHALER = 'inhaler', 'พ่น / สูด'
        OTHER = 'other', 'อื่น ๆ'

    class Route(models.TextChoices):
        ORAL = 'oral', 'ทางปาก'
        TUBE = 'tube', 'ทางสาย'
        INJECTION = 'injection', 'ฉีด'
        TOPICAL = 'topical', 'ทาภายนอก'
        INHALED = 'inhaled', 'สูดดม'
        OTHER = 'other', 'อื่น ๆ'

    class Status(models.TextChoices):
        ACTIVE = 'active', 'ใช้อยู่'
        PAUSED = 'paused', 'พักยา'
        STOPPED = 'stopped', 'หยุดยา'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='medications')
    name = models.CharField('ชื่อยา', max_length=150)
    strength = models.CharField('ความแรง', max_length=50, blank=True)
    form = models.CharField('รูปแบบ', max_length=10, choices=Form.choices)
    dose_text = models.CharField('ขนาดต่อครั้ง', max_length=100)
    route = models.CharField('ทางที่ให้', max_length=10, choices=Route.choices)
    instructions = models.CharField('วิธีใช้', max_length=255, blank=True)
    is_prn = models.BooleanField('ใช้เมื่อมีอาการ', default=False)
    start_date = models.DateField('เริ่มใช้')
    end_date = models.DateField('ใช้ถึง', null=True, blank=True)
    doctor = models.ForeignKey('appointments.Doctor', on_delete=models.SET_NULL, null=True, blank=True)
    source_appointment = models.ForeignKey('appointments.Appointment', on_delete=models.SET_NULL,
                                           null=True, blank=True)
    stock_qty = models.IntegerField('คงเหลือ', null=True, blank=True)
    low_stock_at = models.IntegerField('เตือนเมื่อเหลือ', null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE)
    stop_reason = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'medications'
        verbose_name = verbose_name_plural = 'ยา'

    def __str__(self):
        return f'{self.name} {self.strength}'.strip()


class MedicationSchedule(TimeStampedModel):
    medication = models.ForeignKey(Medication, on_delete=models.CASCADE, related_name='schedules')
    time_of_day = models.TimeField('เวลา (ไทย)')
    days_of_week = models.JSONField('วันในสัปดาห์', null=True, blank=True)

    class Meta:
        db_table = 'medication_schedules'
        ordering = ['time_of_day']
        verbose_name = verbose_name_plural = 'เวลาให้ยา'


class MedicationLog(PatientLogBase):
    class Status(models.TextChoices):
        GIVEN = 'given', 'ให้แล้ว'
        SKIPPED = 'skipped', 'ข้าม'
        REFUSED = 'refused', 'ผู้ป่วยไม่ยอม'
        VOMITED = 'vomited', 'อาเจียนออก'

    medication = models.ForeignKey(Medication, on_delete=models.CASCADE, related_name='logs')
    schedule = models.ForeignKey(MedicationSchedule, on_delete=models.SET_NULL, null=True, blank=True)
    scheduled_for = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices)

    class Meta(PatientLogBase.Meta):
        db_table = 'medication_logs'
        verbose_name = verbose_name_plural = 'บันทึกให้ยา'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='medlog_pl_idx')]


class VitalSign(PatientLogBase):
    METRICS = ['temperature_c', 'systolic', 'diastolic', 'pulse_bpm', 'respiratory_rate', 'spo2', 'blood_sugar']

    temperature_c = models.DecimalField('อุณหภูมิ (°C)', max_digits=4, decimal_places=1, null=True, blank=True,
                                        validators=[Min(30), Max(45)])
    systolic = models.PositiveSmallIntegerField('ความดันตัวบน', null=True, blank=True,
                                                validators=[Min(40), Max(300)])
    diastolic = models.PositiveSmallIntegerField('ความดันตัวล่าง', null=True, blank=True,
                                                 validators=[Min(20), Max(200)])
    pulse_bpm = models.PositiveSmallIntegerField('ชีพจร (ครั้ง/นาที)', null=True, blank=True,
                                                 validators=[Min(20), Max(250)])
    respiratory_rate = models.PositiveSmallIntegerField('การหายใจ (ครั้ง/นาที)', null=True, blank=True,
                                                        validators=[Min(4), Max(80)])
    spo2 = models.PositiveSmallIntegerField('SpO₂ (%)', null=True, blank=True, validators=[Min(50), Max(100)])
    blood_sugar = models.PositiveSmallIntegerField('น้ำตาลในเลือด (mg/dL)', null=True, blank=True,
                                                   validators=[Min(10), Max(800)])

    class Meta(PatientLogBase.Meta):
        db_table = 'vital_signs'
        verbose_name = verbose_name_plural = 'สัญญาณชีพ'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='vitals_pl_idx')]

    def clean(self):
        if all(getattr(self, m) is None for m in self.METRICS):
            raise ValidationError('กรอกอย่างน้อย 1 ค่า')


class ProfessionalAlertRule(TimeStampedModel):
    class Operator(models.TextChoices):
        GT = 'gt', 'มากกว่า'
        LT = 'lt', 'น้อยกว่า'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='alert_rules')
    professional = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    metric = models.CharField(max_length=20, choices=[(m, m) for m in VitalSign.METRICS])
    operator = models.CharField(max_length=2, choices=Operator.choices)
    threshold = models.DecimalField(max_digits=6, decimal_places=1)
    consecutive_count = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)

    class Meta:
        db_table = 'professional_alert_rules'
        verbose_name = verbose_name_plural = 'เกณฑ์แจ้งเตือนของแพทย์'


class PressureWound(SoftDeleteModel):
    class Location(models.TextChoices):
        SACRUM = 'sacrum', 'กระเบนเหน็บ'
        COCCYX = 'coccyx', 'ก้นกบ'
        HIP_LEFT = 'hip_left', 'สะโพกซ้าย'
        HIP_RIGHT = 'hip_right', 'สะโพกขวา'
        HEEL_LEFT = 'heel_left', 'ส้นเท้าซ้าย'
        HEEL_RIGHT = 'heel_right', 'ส้นเท้าขวา'
        SHOULDER_BLADE = 'shoulder_blade', 'สะบัก'
        ELBOW = 'elbow', 'ข้อศอก'
        BACK_OF_HEAD = 'back_of_head', 'ท้ายทอย'
        EAR = 'ear', 'ใบหู'
        OTHER = 'other', 'อื่น ๆ'

    class Status(models.TextChoices):
        OPEN = 'open', 'เปิดแผล'
        HEALING = 'healing', 'กำลังหาย'
        HEALED = 'healed', 'หายแล้ว'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='wounds')
    location = models.CharField('ตำแหน่ง', max_length=16, choices=Location.choices)
    location_note = models.CharField('รายละเอียดตำแหน่ง', max_length=100, blank=True)
    first_found_on = models.DateField('พบครั้งแรก')
    found_turning_log = models.ForeignKey('carelogs.TurningLog', on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.OPEN)
    healed_on = models.DateField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'pressure_wounds'
        verbose_name = verbose_name_plural = 'แผลกดทับ'

    def __str__(self):
        return self.get_location_display()


class WoundAssessment(PatientLogBase):
    class Stage(models.TextChoices):
        S1 = '1', 'ระดับ 1'
        S2 = '2', 'ระดับ 2'
        S3 = '3', 'ระดับ 3'
        S4 = '4', 'ระดับ 4'
        UNSTAGEABLE = 'unstageable', 'ประเมินระดับไม่ได้'
        DEEP_TISSUE = 'deep_tissue', 'บาดเจ็บเนื้อเยื่อลึก'
        UNKNOWN = 'unknown', 'ไม่ทราบ'

    class Exudate(models.TextChoices):
        NONE = 'none', 'ไม่มี'
        LIGHT = 'light', 'น้อย'
        MODERATE = 'moderate', 'ปานกลาง'
        HEAVY = 'heavy', 'มาก'

    wound = models.ForeignKey(PressureWound, on_delete=models.CASCADE, related_name='assessments')
    stage = models.CharField(max_length=12, choices=Stage.choices, default=Stage.UNKNOWN)
    length_cm = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    width_cm = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    depth_cm = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    exudate = models.CharField(max_length=8, choices=Exudate.choices, blank=True)
    infection_signs = models.BooleanField('มีอาการติดเชื้อ', default=False)
    dressing = models.CharField('วัสดุปิดแผล', max_length=100, blank=True)

    class Meta(PatientLogBase.Meta):
        db_table = 'wound_assessments'
        verbose_name = verbose_name_plural = 'ประเมินแผล'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='wound_pl_idx')]
