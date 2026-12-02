"""ตารางของระบบ (กลุ่ม 6 บางส่วน) + คลาสแม่ที่ทุก app ใช้ร่วมกัน"""

from django.conf import settings
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """ทุกตารางมี created_at / updated_at (Django เก็บเป็น UTC)"""

    created_at = models.DateTimeField('สร้างเมื่อ', auto_now_add=True)
    updated_at = models.DateTimeField('แก้ไขเมื่อ', auto_now=True)

    class Meta:
        abstract = True


class ActiveManager(models.Manager):
    """ซ่อนแถวที่ถูก soft delete"""

    def get_queryset(self):
        return super().get_queryset().filter(deleted_at__isnull=True)


class SoftDeleteModel(TimeStampedModel):
    deleted_at = models.DateTimeField('ลบเมื่อ', null=True, blank=True)

    objects = ActiveManager()
    all_objects = models.Manager()

    class Meta:
        abstract = True

    def soft_delete(self):
        self.deleted_at = timezone.now()
        self.save(update_fields=['deleted_at', 'updated_at'])


class PatientLogBase(SoftDeleteModel):
    """คอลัมน์ร่วมของตารางบันทึก (กลุ่ม 4 และกลุ่ม 7)"""

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, verbose_name='ผู้ป่วย')
    logged_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT,
                                  related_name='+', verbose_name='ผู้บันทึก')
    logged_at = models.DateTimeField('เวลา', default=timezone.now)
    note = models.CharField('หมายเหตุ', max_length=255, blank=True)

    class Meta:
        abstract = True
        ordering = ['-logged_at']


class Attachment(TimeStampedModel):
    class OwnerType(models.TextChoices):
        APPOINTMENT = 'appointment', 'นัดหมาย'
        RECOMMENDATION = 'recommendation', 'คำแนะนำ'
        QUESTION_MESSAGE = 'question_message', 'ข้อความถาม-ตอบ'
        WOUND_ASSESSMENT = 'wound_assessment', 'ประเมินแผล'
        PATIENT = 'patient', 'ผู้ป่วย'

    class Category(models.TextChoices):
        APPOINTMENT_SLIP = 'appointment_slip', 'ใบนัด'
        PRESCRIPTION = 'prescription', 'ใบสั่งยา'
        LAB_RESULT = 'lab_result', 'ผลตรวจ'
        PHOTO = 'photo', 'รูปภาพ'
        VIDEO = 'video', 'วิดีโอ'
        OTHER = 'other', 'อื่น ๆ'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='attachments')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    owner_type = models.CharField(max_length=20, choices=OwnerType.choices)
    owner_id = models.BigIntegerField()
    category = models.CharField('ประเภทไฟล์', max_length=20, choices=Category.choices)
    file = models.FileField('ไฟล์', upload_to='attachments/%Y/%m/', db_column='file_path', max_length=255)
    original_name = models.CharField(max_length=255, blank=True)
    mime_type = models.CharField(max_length=100)
    size_bytes = models.PositiveIntegerField()
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'attachments'
        verbose_name = verbose_name_plural = 'ไฟล์แนบ'
        indexes = [models.Index(fields=['owner_type', 'owner_id'], name='attach_owner_idx')]

    def __str__(self):
        return self.original_name or self.file.name


class Notification(TimeStampedModel):
    class Severity(models.TextChoices):
        INFO = 'info', 'ทั่วไป'
        WARNING = 'warning', 'เตือน'
        URGENT = 'urgent', 'ด่วน'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, null=True, blank=True)
    type = models.CharField(max_length=50)
    severity = models.CharField(max_length=10, choices=Severity.choices, default=Severity.INFO)
    message = models.CharField(max_length=255)
    link_url = models.CharField(max_length=255, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'notifications'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'การแจ้งเตือน'
        indexes = [models.Index(fields=['user', 'read_at'], name='notif_user_read_idx')]

    def __str__(self):
        return self.message


class AuditLog(models.Model):
    """เพิ่มแถวได้อย่างเดียว ไม่มีการแก้หรือลบ และไม่มี updated_at"""

    class Action(models.TextChoices):
        CREATE = 'create', 'สร้าง'
        UPDATE = 'update', 'แก้ไข'
        DELETE = 'delete', 'ลบ'
        VIEW = 'view', 'เข้าดู'
        GRANT = 'grant', 'ให้สิทธิ์'
        REVOKE = 'revoke', 'ถอนสิทธิ์'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')
    patient = models.ForeignKey('patients.Patient', on_delete=models.SET_NULL, null=True, blank=True,
                                db_index=True)
    action = models.CharField(max_length=10, choices=Action.choices)
    table_name = models.CharField(max_length=50)
    record_id = models.BigIntegerField(null=True, blank=True)
    old_values = models.JSONField(null=True, blank=True)
    new_values = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'audit_logs'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'ประวัติการใช้งาน (audit)'

    def __str__(self):
        return f'{self.user} {self.action} {self.table_name}#{self.record_id}'
