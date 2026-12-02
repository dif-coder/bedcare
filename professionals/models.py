"""กลุ่ม 2: บุคลากรทางการแพทย์"""

from django.conf import settings
from django.db import models

from core.models import TimeStampedModel

User = settings.AUTH_USER_MODEL

RECOMMENDATION_CATEGORIES = [
    ('general', 'ทั่วไป'),
    ('diet', 'อาหาร'),
    ('physio', 'กายภาพ'),
    ('wound', 'แผล'),
    ('watch_for', 'อาการที่ต้องสังเกต'),
    ('see_doctor', 'ควรพบแพทย์'),
]


class ProfessionalProfile(TimeStampedModel):
    class Profession(models.TextChoices):
        DOCTOR = 'doctor', 'แพทย์'
        NURSE = 'nurse', 'พยาบาล'
        PHYSIOTHERAPIST = 'physiotherapist', 'นักกายภาพบำบัด'
        OTHER = 'other', 'อื่น ๆ'

    class VerifyStatus(models.TextChoices):
        PENDING = 'pending', 'รอตรวจสอบ'
        APPROVED = 'approved', 'อนุมัติแล้ว'
        REJECTED = 'rejected', 'ปฏิเสธ'
        SUSPENDED = 'suspended', 'ระงับ'

    user = models.OneToOneField(User, on_delete=models.CASCADE, primary_key=True,
                                related_name='professional_profile')
    profession = models.CharField('วิชาชีพ', max_length=16, choices=Profession.choices)
    license_no = models.CharField('เลขใบอนุญาต', max_length=30)
    specialty = models.CharField('สาขา', max_length=100, blank=True)
    workplace = models.CharField('สถานที่ทำงาน', max_length=150, blank=True)
    license_doc = models.FileField('เอกสารใบอนุญาต', upload_to='licenses/', db_column='license_doc_path',
                                   max_length=255)
    verify_status = models.CharField('สถานะ', max_length=10, choices=VerifyStatus.choices,
                                     default=VerifyStatus.PENDING)
    reviewed_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.TextField('เหตุผล', blank=True)

    class Meta:
        db_table = 'professional_profiles'
        verbose_name = verbose_name_plural = 'ข้อมูลวิชาชีพ'
        constraints = [models.UniqueConstraint(fields=['profession', 'license_no'], name='uniq_license')]

    def __str__(self):
        return f'{self.user} ({self.get_profession_display()})'


class RecommendationTemplate(TimeStampedModel):
    professional = models.ForeignKey(User, on_delete=models.CASCADE, related_name='recommendation_templates')
    category = models.CharField(max_length=12, choices=RECOMMENDATION_CATEGORIES)
    title = models.CharField(max_length=150)
    body = models.TextField()

    class Meta:
        db_table = 'recommendation_templates'
        verbose_name = verbose_name_plural = 'แม่แบบคำแนะนำ'

    def __str__(self):
        return self.title
