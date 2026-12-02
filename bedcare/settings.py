"""
Django settings for BedCare.

ค่าลับ (SECRET_KEY, รหัสอีเมล ฯลฯ) อ่านจากไฟล์ .env ที่ไม่ commit — ดู .env.example
"""

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).lower() in ('1', 'true', 'yes')


SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'dev-only-insecure-key-change-me')
DEBUG = env_bool('DJANGO_DEBUG', True)
ALLOWED_HOSTS = [h.strip() for h in os.environ.get('DJANGO_ALLOWED_HOSTS', '').split(',') if h.strip()]
CSRF_TRUSTED_ORIGINS = [o.strip() for o in os.environ.get('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',')
                        if o.strip()]

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # BedCare apps
    'core',
    'accounts',
    'patients',
    'carelogs',
    'appointments',
    'clinical',
    'professionals',
    'communication',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'bedcare.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.bedcare',
            ],
        },
    },
]

WSGI_APPLICATION = 'bedcare.wsgi.application'

# Database — SQLite ไฟล์เดียว เปิด WAL ให้อ่านได้ระหว่างมีคนเขียน
# บน host ที่เก็บไฟล์บน network storage (เช่น PythonAnywhere) ให้ตั้ง SQLITE_WAL=False ใน .env
SQLITE_OPTIONS = {'transaction_mode': 'IMMEDIATE', 'timeout': 20}
if env_bool('SQLITE_WAL', True):
    SQLITE_OPTIONS['init_command'] = 'PRAGMA journal_mode=WAL;'

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
        'OPTIONS': SQLITE_OPTIONS,
    }
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Users — Custom User Model ต้องตั้งก่อน migrate ครั้งแรก
AUTH_USER_MODEL = 'accounts.User'
AUTHENTICATION_BACKENDS = ['accounts.backends.EmailOrPhoneBackend']

PASSWORD_HASHERS = [
    'django.contrib.auth.hashers.Argon2PasswordHasher',
    'django.contrib.auth.hashers.PBKDF2PasswordHasher',
]

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 8}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'accounts.validators.LetterAndDigitValidator'},
]

LOGIN_URL = 'accounts:login'
LOGIN_REDIRECT_URL = 'home'
LOGOUT_REDIRECT_URL = 'home'
PASSWORD_RESET_TIMEOUT = 60 * 60  # ลิงก์รีเซ็ตรหัสผ่านอายุ 1 ชม.
EMAIL_VERIFY_HOURS = 24
INVITATION_DAYS = 7
POLICY_VERSION = 'v1.0'
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_MINUTES = 15

# Internationalization — Django เก็บ UTC แล้วแปลงเป็นเวลาไทยตอนแสดง
LANGUAGE_CODE = 'th'
TIME_ZONE = 'Asia/Bangkok'
USE_I18N = True
USE_TZ = True

# Static files — media/ ไม่เปิดเป็น URL สาธารณะ ต้องโหลดผ่าน view ที่ตรวจสิทธิ์
STATIC_URL = 'static/'
STATICFILES_DIRS = [BASE_DIR / 'static']
STATIC_ROOT = BASE_DIR / 'staticfiles'
MEDIA_ROOT = BASE_DIR / 'media'
FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 10 * 1024 * 1024

# Email — ตอนพัฒนาแสดงอีเมลใน console, ตอนขึ้นจริงตั้ง SMTP ใน .env
EMAIL_BACKEND = os.environ.get('EMAIL_BACKEND', 'django.core.mail.backends.console.EmailBackend')
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'smtp.gmail.com')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', 587))
EMAIL_USE_TLS = env_bool('EMAIL_USE_TLS', True)
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'BedCare <no-reply@bedcare.local>')
SITE_URL = os.environ.get('SITE_URL', 'http://127.0.0.1:8000')

# HTTPS เมื่อขึ้นเว็บจริง (DEBUG=False)
if not DEBUG:
    SECURE_SSL_REDIRECT = env_bool('DJANGO_SECURE_SSL_REDIRECT', True)
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SECURE_HSTS_SECONDS = 60 * 60 * 24
    SECURE_CONTENT_TYPE_NOSNIFF = True

from django.contrib.messages import constants as message_constants  # noqa: E402

MESSAGE_TAGS = {message_constants.ERROR: 'danger'}
