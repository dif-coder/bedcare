"""กลุ่ม 4: การดูแลประจำวัน"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

from core.models import PatientLogBase, TimeStampedModel

User = settings.AUTH_USER_MODEL


class CareSettings(models.Model):
    patient = models.OneToOneField('patients.Patient', on_delete=models.CASCADE, primary_key=True,
                                   related_name='care_settings')
    turn_interval_min = models.PositiveSmallIntegerField('พลิกตัวทุก (นาที)', default=120,
                                                         validators=[MinValueValidator(15)])
    turn_active_start = models.TimeField('เริ่มนับพลิกตัว', null=True, blank=True)
    turn_active_end = models.TimeField('หยุดนับพลิกตัว', null=True, blank=True)
    water_goal_ml = models.PositiveSmallIntegerField('เป้าหมายน้ำต่อวัน (มล.)', null=True, blank=True,
                                                     help_text='กรอกตามที่แพทย์แนะนำ ระบบไม่ตั้งให้')
    alert_no_urine_hours = models.PositiveSmallIntegerField('เตือนเมื่อไม่ปัสสาวะเกิน (ชม.)', default=8)
    alert_no_stool_days = models.PositiveSmallIntegerField('เตือนเมื่อไม่ถ่ายเกิน (วัน)', default=3)
    alert_pain_level = models.PositiveSmallIntegerField('เตือนเมื่อปวดตั้งแต่ระดับ', default=7,
                                                        validators=[MaxValueValidator(10)])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'care_settings'
        verbose_name = verbose_name_plural = 'ค่าตั้งการดูแล'


class TurningLog(PatientLogBase):
    class Position(models.TextChoices):
        SUPINE = 'supine', 'นอนหงาย'
        LEFT = 'left', 'ตะแคงซ้าย'
        RIGHT = 'right', 'ตะแคงขวา'
        HEAD_UP = 'head_up', 'นั่ง / ยกหัวเตียง'

    class Skin(models.TextChoices):
        NORMAL = 'normal', 'ผิวปกติ'
        RED = 'red', 'ผิวแดง'
        WOUND = 'wound', 'พบแผล'

    position = models.CharField('ท่า', max_length=8, choices=Position.choices)
    skin_status = models.CharField('ผิวหนัง', max_length=8, choices=Skin.choices, default=Skin.NORMAL)

    class Meta(PatientLogBase.Meta):
        db_table = 'turning_logs'
        verbose_name = verbose_name_plural = 'บันทึกพลิกตัว'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='turning_pl_idx')]


class MealLog(PatientLogBase):
    class Meal(models.TextChoices):
        BREAKFAST = 'breakfast', 'มื้อเช้า'
        LUNCH = 'lunch', 'มื้อกลางวัน'
        DINNER = 'dinner', 'มื้อเย็น'
        SNACK = 'snack', 'ของว่าง'
        OTHER = 'other', 'อื่น ๆ'

    class Method(models.TextChoices):
        ORAL = 'oral', 'ทางปาก'
        TUBE = 'tube', 'ทางสาย'

    PORTIONS = [(0, '0%'), (25, '25%'), (50, '50%'), (75, '75%'), (100, '100%')]
    ISSUES = [('choking', 'สำลัก'), ('vomiting', 'อาเจียน'), ('refused', 'ไม่ยอมกิน')]

    meal = models.CharField('มื้อ', max_length=10, choices=Meal.choices)
    feeding_method = models.CharField('วิธีให้อาหาร', max_length=5, choices=Method.choices, default=Method.ORAL)
    menu = models.CharField('เมนู', max_length=150, blank=True)
    portion_eaten = models.PositiveSmallIntegerField('กินได้', choices=PORTIONS, default=100)
    tube_volume_ml = models.PositiveSmallIntegerField('ปริมาณทางสาย (มล.)', null=True, blank=True)
    issues = models.JSONField('ปัญหา', default=list, blank=True)

    class Meta(PatientLogBase.Meta):
        db_table = 'meal_logs'
        verbose_name = verbose_name_plural = 'บันทึกอาหาร'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='meal_pl_idx')]

    def issues_display(self):
        names = dict(self.ISSUES)
        return ', '.join(names.get(i, i) for i in self.issues or [])


class FluidLog(PatientLogBase):
    volume_ml = models.PositiveSmallIntegerField('ปริมาณ (มล.)', validators=[MinValueValidator(1)])

    class Meta(PatientLogBase.Meta):
        db_table = 'fluid_logs'
        verbose_name = verbose_name_plural = 'บันทึกดื่มน้ำ'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='fluid_pl_idx')]


class ExcretionLog(PatientLogBase):
    class Type(models.TextChoices):
        URINE = 'urine', 'ปัสสาวะ'
        STOOL = 'stool', 'อุจจาระ'
        BOTH = 'both', 'ทั้งสองอย่าง'

    class Method(models.TextChoices):
        DIAPER = 'diaper', 'ผ้าอ้อม'
        CATHETER = 'catheter', 'สายสวน'
        BEDPAN = 'bedpan', 'หม้อนอน'
        TOILET = 'toilet', 'ห้องน้ำ'

    class Amount(models.TextChoices):
        LOW = 'low', 'น้อย'
        NORMAL = 'normal', 'ปกติ'
        HIGH = 'high', 'มาก'

    class UrineColor(models.TextChoices):
        CLEAR = 'clear', 'ใส'
        LIGHT_YELLOW = 'light_yellow', 'เหลืองอ่อน'
        DARK_YELLOW = 'dark_yellow', 'เหลืองเข้ม'
        CLOUDY = 'cloudy', 'ขุ่น'
        BLOODY = 'bloody', 'มีเลือดปน'

    class Stool(models.TextChoices):
        HARD = 'hard', 'แข็ง'
        NORMAL = 'normal', 'ปกติ'
        LOOSE = 'loose', 'เหลว'
        WATERY = 'watery', 'เป็นน้ำ'

    excretion_type = models.CharField('ประเภท', max_length=6, choices=Type.choices)
    method = models.CharField('วิธี', max_length=10, choices=Method.choices, default=Method.DIAPER)
    urine_amount = models.CharField('ปริมาณปัสสาวะ', max_length=6, choices=Amount.choices, blank=True)
    urine_ml = models.PositiveSmallIntegerField('ปัสสาวะ (มล.)', null=True, blank=True)
    urine_color = models.CharField('สีปัสสาวะ', max_length=14, choices=UrineColor.choices, blank=True)
    stool_type = models.CharField('ลักษณะอุจจาระ', max_length=6, choices=Stool.choices, blank=True)
    abnormal_found = models.BooleanField('พบความผิดปกติ', default=False)
    diaper_changed = models.BooleanField('เปลี่ยนผ้าอ้อมแล้ว', default=False)

    class Meta(PatientLogBase.Meta):
        db_table = 'excretion_logs'
        verbose_name = verbose_name_plural = 'บันทึกขับถ่าย'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='excretion_pl_idx')]

    @property
    def has_urine(self):
        return self.excretion_type in ('urine', 'both')

    @property
    def has_stool(self):
        return self.excretion_type in ('stool', 'both')


class HygieneLog(PatientLogBase):
    class Activity(models.TextChoices):
        BATH = 'bath', 'อาบน้ำ / เช็ดตัว'
        ORAL_CARE = 'oral_care', 'ทำความสะอาดช่องปาก'
        HAIR_WASH = 'hair_wash', 'สระผม'
        NAIL_TRIM = 'nail_trim', 'ตัดเล็บ'
        LOTION = 'lotion', 'ทาโลชั่น'
        LINEN_CHANGE = 'linen_change', 'เปลี่ยนผ้าปูที่นอน'
        CATHETER_CARE = 'catheter_care', 'ดูแลสายสวน'
        EXERCISE = 'exercise', 'ออกกำลังกาย / ขยับข้อ'

    activity = models.CharField('กิจกรรม', max_length=14, choices=Activity.choices)

    class Meta(PatientLogBase.Meta):
        db_table = 'hygiene_logs'
        verbose_name = verbose_name_plural = 'บันทึกความสะอาด'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='hygiene_pl_idx')]


class DailyNote(PatientLogBase):
    class Mood(models.TextChoices):
        CALM = 'calm', 'สงบ'
        RESTLESS = 'restless', 'กระสับกระส่าย'
        DROWSY = 'drowsy', 'ซึม / ง่วง'
        IRRITABLE = 'irritable', 'หงุดหงิด'

    class Sleep(models.TextChoices):
        GOOD = 'good', 'หลับดี'
        WAKING = 'waking', 'ตื่นบ่อย'
        INSOMNIA = 'insomnia', 'นอนไม่หลับ'

    pain_level = models.PositiveSmallIntegerField('ระดับความปวด (0–10)', null=True, blank=True,
                                                  validators=[MaxValueValidator(10)])
    mood = models.CharField('อารมณ์', max_length=10, choices=Mood.choices, blank=True)
    sleep = models.CharField('การนอน', max_length=10, choices=Sleep.choices, blank=True)
    symptoms = models.JSONField('อาการ', default=list, blank=True)

    class Meta(PatientLogBase.Meta):
        db_table = 'daily_notes'
        verbose_name = verbose_name_plural = 'หมายเหตุประจำวัน'
        indexes = [models.Index(fields=['patient', 'logged_at'], name='dailynote_pl_idx')]


class ChecklistTemplate(TimeStampedModel):
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='checklist_templates')
    title = models.CharField('งาน', max_length=100)
    sort_order = models.SmallIntegerField('ลำดับ', default=0)
    is_active = models.BooleanField('ใช้งาน', default=True)

    class Meta:
        db_table = 'checklist_templates'
        ordering = ['sort_order', 'id']
        verbose_name = verbose_name_plural = 'แม่แบบงานประจำ'

    def __str__(self):
        return self.title


class ChecklistItem(TimeStampedModel):
    template = models.ForeignKey(ChecklistTemplate, on_delete=models.CASCADE, related_name='items')
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE)
    care_date = models.DateField('วันที่ (เวลาไทย)')
    done_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    done_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'checklist_items'
        ordering = ['template__sort_order', 'template_id']
        verbose_name = verbose_name_plural = 'งานประจำวัน'
        constraints = [models.UniqueConstraint(fields=['template', 'care_date'], name='uniq_checklist_day')]


class Handover(TimeStampedModel):
    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='handovers')
    from_user = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    period_start = models.DateTimeField()
    period_end = models.DateTimeField()
    summary = models.JSONField()
    message = models.TextField('ข้อความฝาก', blank=True)
    acknowledged_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    acknowledged_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'handovers'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'ส่งเวร'
