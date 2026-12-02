"""กลุ่ม 1: ผู้ใช้และการยืนยันตัวตน"""

import hashlib
import secrets
from datetime import timedelta

from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models
from django.utils import timezone

thai_phone = RegexValidator(r'^0\d{9}$', 'เบอร์โทรต้องเป็นตัวเลข 10 หลัก ขึ้นต้นด้วย 0')


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError('ต้องมีอีเมล')
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault('is_staff', False)
        extra.setdefault('is_superuser', False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=User.Role.ADMIN,
                     status=User.Status.ACTIVE, email_verified_at=timezone.now())
        extra.setdefault('full_name', 'Admin')
        return self._create_user(email, password, **extra)


class User(AbstractUser):
    """ตาราง users — ล็อกอินด้วยอีเมลหรือเบอร์โทร (ไม่มี username)"""

    class Role(models.TextChoices):
        CAREGIVER = 'caregiver', 'ผู้ดูแล'
        PROFESSIONAL = 'professional', 'แพทย์ / บุคลากร'
        ADMIN = 'admin', 'Admin'

    class Status(models.TextChoices):
        UNVERIFIED = 'unverified', 'ยังไม่ยืนยันอีเมล'
        ACTIVE = 'active', 'ใช้งานได้'
        SUSPENDED = 'suspended', 'ถูกระงับ'

    username = None
    first_name = None
    last_name = None

    full_name = models.CharField('ชื่อ-นามสกุล', max_length=150)
    email = models.EmailField('อีเมล', max_length=191, unique=True)
    phone = models.CharField('เบอร์โทรศัพท์', max_length=10, unique=True, null=True, blank=True,
                             validators=[thai_phone])
    role = models.CharField('ประเภทบัญชี', max_length=20, choices=Role.choices, default=Role.CAREGIVER)
    status = models.CharField('สถานะ', max_length=20, choices=Status.choices, default=Status.UNVERIFIED)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    profile_image = models.ImageField('รูปโปรไฟล์', upload_to='profiles/', null=True, blank=True)
    province = models.CharField('จังหวัด', max_length=100, blank=True)
    backup_phone = models.CharField('เบอร์สำรอง', max_length=10, blank=True, validators=[thai_phone])
    deleted_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = UserManager()

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['full_name']

    class Meta:
        db_table = 'users'
        verbose_name = verbose_name_plural = 'ผู้ใช้'

    def __str__(self):
        return self.full_name or self.email

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.full_name.split()[0] if self.full_name else self.email

    @property
    def is_professional(self):
        return self.role == self.Role.PROFESSIONAL

    @property
    def is_verified_professional(self):
        profile = getattr(self, 'professional_profile', None)
        return self.is_professional and profile is not None and profile.verify_status == 'approved'


def hash_token(raw):
    return hashlib.sha256(raw.encode()).hexdigest()


class UserToken(models.Model):
    class Type(models.TextChoices):
        VERIFY_EMAIL = 'verify_email', 'ยืนยันอีเมล'
        RESET_PASSWORD = 'reset_password', 'รีเซ็ตรหัสผ่าน'
        PHONE_OTP = 'phone_otp', 'OTP โทรศัพท์'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='tokens')
    type = models.CharField(max_length=20, choices=Type.choices)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'user_tokens'
        verbose_name = verbose_name_plural = 'โทเคนผู้ใช้'

    @classmethod
    def issue(cls, user, type_, hours):
        """สร้างโทเคนใหม่ คืนค่าโทเคนจริง (เก็บในฐานข้อมูลแค่ค่า SHA-256)"""
        raw = secrets.token_urlsafe(32)
        cls.objects.create(user=user, type=type_, token_hash=hash_token(raw),
                           expires_at=timezone.now() + timedelta(hours=hours))
        return raw

    @classmethod
    def lookup(cls, raw, type_):
        return cls.objects.filter(token_hash=hash_token(raw), type=type_).select_related('user').first()

    @property
    def is_usable(self):
        return self.used_at is None and self.expires_at > timezone.now()


class LoginAttempt(models.Model):
    class Action(models.TextChoices):
        LOGIN = 'login', 'เข้าสู่ระบบ'
        REGISTER = 'register', 'สมัคร'
        RESET = 'reset', 'รีเซ็ตรหัส'

    ip_address = models.GenericIPAddressField()
    identifier = models.CharField(max_length=191, blank=True)
    action = models.CharField(max_length=10, choices=Action.choices)
    success = models.BooleanField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'login_attempts'
        verbose_name = verbose_name_plural = 'ประวัติการล็อกอิน'
        indexes = [models.Index(fields=['ip_address', 'created_at'], name='login_ip_time_idx')]


class Consent(models.Model):
    class Type(models.TextChoices):
        PRIVACY_POLICY = 'privacy_policy', 'นโยบายความเป็นส่วนตัว'
        HEALTH_DATA = 'health_data', 'ความยินยอมข้อมูลสุขภาพ'
        PROFESSIONAL_TERMS = 'professional_terms', 'ข้อตกลงบุคลากรการแพทย์'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='consents')
    consent_type = models.CharField(max_length=20, choices=Type.choices)
    policy_version = models.CharField(max_length=20)
    accepted_at = models.DateTimeField(default=timezone.now)
    withdrawn_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'consents'
        verbose_name = verbose_name_plural = 'ความยินยอม (PDPA)'
