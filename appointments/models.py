"""กลุ่ม 5: นัดหมอ"""

from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel

User = settings.AUTH_USER_MODEL


class Facility(TimeStampedModel):
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='facilities')
    name = models.CharField('ชื่อสถานพยาบาล', max_length=150)
    department = models.CharField('แผนก / ตึก', max_length=100, blank=True)
    phone = models.CharField('เบอร์โทร', max_length=20, blank=True)
    map_url = models.URLField('ลิงก์แผนที่', max_length=500, blank=True)

    class Meta:
        db_table = 'facilities'
        ordering = ['name']
        verbose_name = verbose_name_plural = 'สถานพยาบาล'

    def __str__(self):
        return f'{self.name} {self.department}'.strip()


class Doctor(TimeStampedModel):
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='doctors')
    facility = models.ForeignKey(Facility, on_delete=models.SET_NULL, null=True, blank=True)
    name = models.CharField('ชื่อแพทย์', max_length=150)
    specialty = models.CharField('สาขา', max_length=100, blank=True)
    phone = models.CharField('เบอร์โทร', max_length=20, blank=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        db_table = 'doctors'
        ordering = ['name']
        verbose_name = verbose_name_plural = 'แพทย์ผู้ดูแล'

    def __str__(self):
        return self.name


class Appointment(SoftDeleteModel):
    class Type(models.TextChoices):
        DOCTOR = 'doctor', 'พบแพทย์'
        BLOOD_TEST = 'blood_test', 'เจาะเลือด'
        WOUND_CARE = 'wound_care', 'ทำแผล'
        PHYSIO = 'physio', 'กายภาพบำบัด'
        VACCINE = 'vaccine', 'ฉีดวัคซีน'
        HOME_VISIT = 'home_visit', 'เยี่ยมบ้าน'
        OTHER = 'other', 'อื่น ๆ'

    class Transport(models.TextChoices):
        PRIVATE_CAR = 'private_car', 'รถส่วนตัว'
        PATIENT_SHUTTLE = 'patient_shuttle', 'รถรับส่งผู้ป่วย'
        AMBULANCE = 'ambulance', 'รถพยาบาล'
        TAXI = 'taxi', 'แท็กซี่'

    class Status(models.TextChoices):
        SCHEDULED = 'scheduled', 'รอถึงวันนัด'
        COMPLETED = 'completed', 'ไปตามนัดแล้ว'
        RESCHEDULED = 'rescheduled', 'เลื่อนนัด'
        CANCELLED = 'cancelled', 'ยกเลิก'
        MISSED = 'missed', 'เลยนัด / ไม่ได้บันทึกผล'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='appointments')
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    title = models.CharField('หัวข้อ', max_length=150)
    appt_type = models.CharField('ประเภท', max_length=12, choices=Type.choices, default=Type.DOCTOR)
    start_at = models.DateTimeField('วันเวลานัด')
    duration_min = models.PositiveSmallIntegerField('ระยะเวลา (นาที)', null=True, blank=True)
    facility = models.ForeignKey(Facility, on_delete=models.PROTECT, verbose_name='สถานที่')
    doctor = models.ForeignKey(Doctor, on_delete=models.SET_NULL, null=True, blank=True, verbose_name='แพทย์')
    reason = models.CharField('เหตุผลที่นัด', max_length=255, blank=True)
    fasting_note = models.CharField('การงดน้ำงดอาหาร', max_length=255, blank=True,
                                    help_text='กรอกตามที่โรงพยาบาลบอก')
    companion = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+',
                                  verbose_name='ผู้พาไป')
    transport = models.CharField('การเดินทาง', max_length=16, choices=Transport.choices, blank=True)
    needs_wheelchair = models.BooleanField('ต้องใช้รถเข็น / เปล', default=False)
    status = models.CharField('สถานะ', max_length=12, choices=Status.choices, default=Status.SCHEDULED)
    status_reason = models.CharField('เหตุผลเลื่อน / ยกเลิก', max_length=255, blank=True)
    rescheduled_to = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True,
                                       related_name='rescheduled_from')
    repeat_every_months = models.PositiveSmallIntegerField('นัดซ้ำทุก (เดือน)', null=True, blank=True)
    result_summary = models.TextField('ผลหลังพบแพทย์', blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'appointments'
        ordering = ['start_at']
        verbose_name = verbose_name_plural = 'นัดหมาย'
        indexes = [models.Index(fields=['patient', 'start_at'], name='appt_patient_start_idx')]

    def __str__(self):
        return f'{self.title} ({self.start_at:%d/%m/%Y})'


class AppointmentPrepItem(TimeStampedModel):
    class Type(models.TextChoices):
        BRING = 'bring', 'สิ่งที่ต้องนำไป'
        QUESTION = 'question', 'คำถามถึงแพทย์'

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='prep_items')
    item_type = models.CharField(max_length=8, choices=Type.choices)
    text = models.CharField(max_length=255)
    is_checked = models.BooleanField(default=False)

    class Meta:
        db_table = 'appointment_prep_items'
        ordering = ['item_type', 'id']
        verbose_name = verbose_name_plural = 'รายการเตรียมตัว'


class AppointmentReminder(TimeStampedModel):
    class Channel(models.TextChoices):
        WEB = 'web', 'แจ้งในเว็บ'
        EMAIL = 'email', 'อีเมล'
        LINE = 'line', 'LINE'

    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name='reminders')
    remind_at = models.DateTimeField()
    channel = models.CharField(max_length=6, choices=Channel.choices, default=Channel.WEB)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'appointment_reminders'
        verbose_name = verbose_name_plural = 'คิวแจ้งเตือนนัด'
        indexes = [models.Index(fields=['remind_at', 'sent_at'], name='reminder_due_idx')]
