"""กลุ่ม 3: ผู้ป่วยและสิทธิ์การเข้าถึง"""

from datetime import date

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q

from accounts.models import thai_phone
from core.models import TimeStampedModel

User = settings.AUTH_USER_MODEL


class Patient(TimeStampedModel):
    class Gender(models.TextChoices):
        MALE = 'male', 'ชาย'
        FEMALE = 'female', 'หญิง'
        UNSPECIFIED = 'unspecified', 'ไม่ระบุ'

    class BloodType(models.TextChoices):
        A = 'A', 'A'
        B = 'B', 'B'
        AB = 'AB', 'AB'
        O = 'O', 'O'
        UNKNOWN = 'unknown', 'ไม่ทราบ'

    class Dependency(models.TextChoices):
        FULL = 'full', 'พึ่งพาทั้งหมด'
        PARTIAL = 'partial', 'พึ่งพาบางส่วน'

    class Diet(models.TextChoices):
        NORMAL = 'normal', 'อาหารปกติ'
        LIQUID = 'liquid', 'อาหารเหลว'
        TUBE = 'tube', 'ให้ทางสาย'

    class AllergyStatus(models.TextChoices):
        UNKNOWN = 'unknown', 'ยังไม่ได้กรอก / ไม่ทราบ'
        NONE = 'none', 'ไม่แพ้'
        HAS = 'has', 'มีประวัติแพ้'

    class Insurance(models.TextChoices):
        UC = 'uc', 'บัตรทอง'
        SSO = 'sso', 'ประกันสังคม'
        CIVIL = 'civil', 'ข้าราชการ'
        PRIVATE = 'private', 'ประกันเอกชน'
        OTHER = 'other', 'อื่น ๆ'

    class Status(models.TextChoices):
        ACTIVE = 'active', 'ดูแลอยู่'
        ARCHIVED = 'archived', 'เก็บถาวร'

    # กลุ่ม A: ข้อมูลทั่วไป
    full_name = models.CharField('ชื่อ-นามสกุล หรือชื่อเล่น', max_length=150)
    birth_date = models.DateField('วันเกิด')
    gender = models.CharField('เพศ', max_length=12, choices=Gender.choices)
    weight_kg = models.DecimalField('น้ำหนัก (กก.)', max_digits=5, decimal_places=1, null=True, blank=True,
                                    validators=[MinValueValidator(1), MaxValueValidator(300)])
    height_cm = models.DecimalField('ส่วนสูง (ซม.)', max_digits=5, decimal_places=1, null=True, blank=True,
                                    validators=[MinValueValidator(30), MaxValueValidator(250)])
    photo = models.ImageField('รูปผู้ป่วย', upload_to='patients/', null=True, blank=True,
                              db_column='photo_path', max_length=255)
    bedridden_cause = models.CharField('สาเหตุที่ติดเตียง', max_length=255, blank=True)
    # กลุ่ม B: สุขภาพ
    blood_type = models.CharField('กรุ๊ปเลือด', max_length=8, choices=BloodType.choices,
                                  default=BloodType.UNKNOWN)
    dependency_level = models.CharField('ระดับการพึ่งพา', max_length=8, choices=Dependency.choices,
                                        blank=True)
    diet_type = models.CharField('ประเภทอาหาร', max_length=8, choices=Diet.choices, blank=True)
    diet_restrictions = models.CharField('ข้อจำกัดอาหาร', max_length=255, blank=True)
    allergy_status = models.CharField('ประวัติแพ้', max_length=8, choices=AllergyStatus.choices,
                                      default=AllergyStatus.UNKNOWN)
    # กลุ่ม C: โรงพยาบาลและสิทธิ์
    hospital_name = models.CharField('โรงพยาบาลหลัก', max_length=150, blank=True)
    insurance_scheme = models.CharField('สิทธิ์การรักษา', max_length=8, choices=Insurance.choices,
                                        blank=True)
    hn = models.CharField('HN', max_length=30, blank=True)
    # กลุ่ม E: ข้อควรระวัง
    care_precautions = models.TextField('ข้อควรระวัง', blank=True,
                                        help_text='เช่น ห้ามตะแคงขวา')
    preferences = models.TextField('ความต้องการและความชอบ', blank=True)

    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    archived_at = models.DateTimeField(null=True, blank=True)
    created_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')

    class Meta:
        db_table = 'patients'
        verbose_name = verbose_name_plural = 'ผู้ป่วย'

    def __str__(self):
        return self.full_name

    @property
    def age(self):
        today = date.today()
        b = self.birth_date
        return today.year - b.year - ((today.month, today.day) < (b.month, b.day))

    @property
    def bmi(self):
        if self.weight_kg and self.height_cm:
            m = float(self.height_cm) / 100
            return round(float(self.weight_kg) / (m * m), 1)
        return None

    def active_caregivers(self):
        return self.caregiver_links.filter(removed_at__isnull=True).select_related('user')


class PatientCondition(TimeStampedModel):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='conditions')
    name = models.CharField('โรค', max_length=100)

    class Meta:
        db_table = 'patient_conditions'
        verbose_name = verbose_name_plural = 'โรคประจำตัว'

    def __str__(self):
        return self.name


class PatientAllergy(TimeStampedModel):
    class Type(models.TextChoices):
        DRUG = 'drug', 'ยา'
        FOOD = 'food', 'อาหาร'
        OTHER = 'other', 'อื่น ๆ'

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='allergies')
    allergy_type = models.CharField('ประเภท', max_length=6, choices=Type.choices, default=Type.DRUG)
    allergen = models.CharField('สิ่งที่แพ้', max_length=150)
    reaction = models.CharField('อาการ', max_length=255, blank=True)

    class Meta:
        db_table = 'patient_allergies'
        verbose_name = verbose_name_plural = 'ประวัติแพ้'

    def __str__(self):
        return self.allergen


class PatientEquipment(TimeStampedModel):
    class Equipment(models.TextChoices):
        FEEDING_TUBE = 'feeding_tube', 'สายให้อาหาร'
        URINARY_CATHETER = 'urinary_catheter', 'สายสวนปัสสาวะ'
        OXYGEN = 'oxygen', 'ออกซิเจน'
        AIR_MATTRESS = 'air_mattress', 'ที่นอนลม'
        OTHER = 'other', 'อื่น ๆ'

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='equipment')
    equipment = models.CharField('อุปกรณ์', max_length=20, choices=Equipment.choices)
    note = models.CharField('หมายเหตุ', max_length=255, blank=True)

    class Meta:
        db_table = 'patient_equipment'
        verbose_name = verbose_name_plural = 'อุปกรณ์ที่ใช้'

    def __str__(self):
        return self.get_equipment_display()


class EmergencyContact(TimeStampedModel):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='emergency_contacts')
    name = models.CharField('ชื่อ', max_length=150)
    relationship = models.CharField('ความสัมพันธ์', max_length=50)
    phone = models.CharField('เบอร์โทร', max_length=10, validators=[thai_phone])
    call_order = models.PositiveSmallIntegerField('ลำดับการโทร', default=1)

    class Meta:
        db_table = 'emergency_contacts'
        ordering = ['call_order']
        verbose_name = verbose_name_plural = 'ผู้ติดต่อฉุกเฉิน'

    def __str__(self):
        return f'{self.name} ({self.relationship})'


class PatientCaregiver(TimeStampedModel):
    class Role(models.TextChoices):
        PRIMARY = 'primary', 'ผู้ดูแลหลัก'
        CO_EDIT = 'co_edit', 'ผู้ดูแลร่วม (บันทึกได้)'
        CO_VIEW = 'co_view', 'ผู้ดูแลร่วม (ดูอย่างเดียว)'

    class Relationship(models.TextChoices):
        CHILD = 'child', 'ลูก'
        SPOUSE = 'spouse', 'คู่สมรส'
        RELATIVE = 'relative', 'ญาติ'
        NURSE = 'nurse', 'พยาบาล'
        HIRED = 'hired', 'ผู้ดูแลที่จ้าง'
        OTHER = 'other', 'อื่น ๆ'

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='caregiver_links')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='caregiver_links')
    role = models.CharField('บทบาท', max_length=8, choices=Role.choices)
    relationship = models.CharField('ความสัมพันธ์', max_length=10, choices=Relationship.choices, blank=True)
    invited_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    removed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'patient_caregivers'
        verbose_name = verbose_name_plural = 'ผู้ดูแลของผู้ป่วย'
        constraints = [
            models.UniqueConstraint(fields=['patient', 'user'], name='uniq_patient_caregiver'),
            models.UniqueConstraint(fields=['patient'], condition=Q(role='primary', removed_at__isnull=True),
                                    name='one_primary_per_patient'),
        ]

    def __str__(self):
        return f'{self.user} → {self.patient} ({self.role})'


class Invitation(TimeStampedModel):
    class Type(models.TextChoices):
        CAREGIVER = 'caregiver', 'ผู้ดูแลร่วม'
        PROFESSIONAL = 'professional', 'แพทย์ / บุคลากร'

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='invitations')
    invited_by = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    invite_type = models.CharField(max_length=12, choices=Type.choices)
    invitee_email = models.EmailField(max_length=191, blank=True)
    caregiver_role = models.CharField(max_length=8, blank=True,
                                      choices=[('co_edit', 'บันทึกได้'), ('co_view', 'ดูอย่างเดียว')])
    scope = models.JSONField(null=True, blank=True)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    accepted_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    accepted_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'invitations'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'คำเชิญ'


class PatientProfessionalAccess(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'ใช้งาน'
        REVOKED = 'revoked', 'ถอนสิทธิ์แล้ว'
        EXPIRED = 'expired', 'หมดอายุ'

    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='professional_access')
    professional = models.ForeignKey(User, on_delete=models.CASCADE, related_name='patient_access')
    granted_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    scope_profile = models.BooleanField('โปรไฟล์และข้อมูลสุขภาพพื้นฐาน', default=True)
    scope_daily_care = models.BooleanField('บันทึกประจำวัน', default=False)
    scope_vitals = models.BooleanField('สัญญาณชีพและกราฟ', default=False)
    scope_medications = models.BooleanField('ข้อมูลยา', default=False)
    scope_wounds = models.BooleanField('รูปแผลกดทับ', default=False)
    scope_files = models.BooleanField('ผลตรวจและไฟล์แนบ', default=False)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'patient_professional_access'
        verbose_name = verbose_name_plural = 'สิทธิ์ของแพทย์ต่อผู้ป่วย'
