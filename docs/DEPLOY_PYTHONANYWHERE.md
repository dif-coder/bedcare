# นำ BedCare ขึ้น PythonAnywhere (บัญชีฟรี)

ในคู่มือนี้ให้แทน `USERNAME` ด้วยชื่อผู้ใช้ PythonAnywhere ของคุณ
เว็บจะอยู่ที่ `https://USERNAME.pythonanywhere.com`

---

## 0. เตรียมก่อน (ทำครั้งเดียว)

### 0.1 สมัคร PythonAnywhere
1. เข้า https://www.pythonanywhere.com → **Pricing & signup** → **Create a Beginner account** (ฟรี)
2. ชื่อผู้ใช้จะกลายเป็นชื่อเว็บ ตั้งให้สั้นและจำง่าย

### 0.2 สร้าง GitHub token (เพราะ repo เป็น Private)
PythonAnywhere ต้องใช้ token แทนรหัสผ่านตอนดึงโค้ด
1. GitHub → รูปโปรไฟล์มุมขวาบน → **Settings** → **Developer settings** → **Personal access tokens** → **Fine-grained tokens** → **Generate new token**
2. Token name: `pythonanywhere-bedcare` · Expiration: เลือกให้เลยวันนำเสนอ
3. Repository access: **Only select repositories** → เลือก `bedcare`
4. Permissions → Repository permissions → **Contents: Read-only**
5. กด Generate แล้ว **คัดลอก token เก็บไว้ชั่วคราว** (GitHub แสดงครั้งเดียว) — ห้ามส่งในแชทหรือ commit ลง repo

### 0.3 สร้าง Gmail App Password (สำหรับส่งอีเมลยืนยัน)
1. บัญชี Google ที่จะใช้ส่งต้องเปิด **2-Step Verification** ก่อน
2. ไปที่ https://myaccount.google.com/apppasswords → ตั้งชื่อ `BedCare` → **Create**
3. จะได้รหัส 16 ตัว เก็บไว้ใส่ใน `.env` ขั้นที่ 3

---

## 1. ดึงโค้ดและสร้าง virtualenv

PythonAnywhere → แท็บ **Consoles** → **Bash**

```bash
git clone https://github.com/dif-coder/bedcare.git
```
- Username: `dif-coder`
- Password: วาง **token** จากขั้น 0.2 (ตอนวางจะไม่เห็นตัวอักษร เป็นเรื่องปกติ)

ดูว่ามี Python เวอร์ชันไหนบ้าง (Django 6.1 ต้องใช้ 3.12 ขึ้นไป เลือกตัวใหม่สุด)
```bash
ls /usr/bin/python3.1*
```

สร้าง virtualenv (สมมติว่ามี 3.13 — ถ้ามีใหม่กว่าให้เปลี่ยนเลข)
```bash
mkvirtualenv --python=/usr/bin/python3.13 bedcare
cd ~/bedcare
pip install -r requirements.txt
```
ครั้งต่อไปที่เปิด console ใหม่ ให้พิมพ์ `workon bedcare` ก่อนทุกครั้ง

---

## 2. สร้าง SECRET_KEY ใหม่

```bash
python -c "from django.core.management.utils import get_random_secret_key as k; print(k())"
```
คัดลอกผลลัพธ์ไว้ใช้ขั้นต่อไป (ห้ามใช้ key เดียวกับในเครื่องตัวเอง)

---

## 3. สร้างไฟล์ .env บนเซิร์ฟเวอร์

```bash
nano ~/bedcare/.env
```
วางข้อความนี้ แล้วแก้ค่าในส่วนที่เป็นตัวพิมพ์ใหญ่

```
DJANGO_SECRET_KEY=วาง_KEY_จากขั้น_2
DJANGO_DEBUG=False
DJANGO_ALLOWED_HOSTS=USERNAME.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://USERNAME.pythonanywhere.com
SITE_URL=https://USERNAME.pythonanywhere.com
SQLITE_WAL=False

EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_USE_TLS=True
EMAIL_HOST_USER=อีเมล_GMAIL_ที่ใช้ส่ง
EMAIL_HOST_PASSWORD=APP_PASSWORD_16_ตัว_ไม่มีเว้นวรรค
DEFAULT_FROM_EMAIL=BedCare <อีเมล_GMAIL_ที่ใช้ส่ง>
```
บันทึก: กด `Ctrl+O` → `Enter` → ออก: `Ctrl+X`

ป้องกันคนอื่นอ่านไฟล์:
```bash
chmod 600 ~/bedcare/.env
```

---

## 4. สร้างฐานข้อมูลและไฟล์ static

```bash
cd ~/bedcare
python manage.py migrate
python manage.py collectstatic --noinput
python manage.py createsuperuser
python manage.py check --deploy
```
- `createsuperuser` จะถามอีเมล ชื่อ และรหัสผ่านของ Admin — ตั้งรหัสใหม่ที่แข็งแรง
- `check --deploy` อาจมีคำเตือนบางข้อ (เช่น HSTS preload) ไม่เป็นไร ขอแค่ไม่มี ERROR
- ข้อมูลตัวอย่างสำหรับนำเสนอ (ไม่บังคับ): `python manage.py seed_demo`

---

## 5. ตั้งค่าแท็บ Web

1. แท็บ **Web** → **Add a new web app** → Next
2. เลือก **Manual configuration** (ห้ามเลือก Django) → เลือก Python เวอร์ชันเดียวกับ virtualenv → Next
3. ในหน้า Web เลื่อนลงไปตั้งค่า:

| หัวข้อ | ค่า |
|---|---|
| **Source code** | `/home/USERNAME/bedcare` |
| **Working directory** | `/home/USERNAME/bedcare` |
| **Virtualenv** | `/home/USERNAME/.virtualenvs/bedcare` |
| **Static files** → URL `/static/` | Directory `/home/USERNAME/bedcare/staticfiles` |
| **Force HTTPS** | Enabled |

**ห้าม** เพิ่ม static mapping ของ `/media/` — ไฟล์ผู้ป่วยต้องเปิดผ่านหน้าที่ตรวจสิทธิ์เท่านั้น

4. หัวข้อ **Code** → คลิกลิงก์ **WSGI configuration file** (`/var/www/USERNAME_pythonanywhere_com_wsgi.py`)
   ลบทุกอย่างในไฟล์ แล้ววางข้อความนี้ (แก้ USERNAME) → **Save**

```python
import os
import sys

path = '/home/USERNAME/bedcare'
if path not in sys.path:
    sys.path.insert(0, path)

os.environ['DJANGO_SETTINGS_MODULE'] = 'bedcare.settings'

from django.core.wsgi import get_wsgi_application
application = get_wsgi_application()
```

5. กลับไปแท็บ Web → กดปุ่มเขียว **Reload USERNAME.pythonanywhere.com**

---

## 6. ทดสอบ

1. เปิด `https://USERNAME.pythonanywhere.com` ควรเห็นหน้าแรกของ BedCare พร้อมสีและฟอนต์
2. สมัครสมาชิกด้วยอีเมลจริง → ต้องได้อีเมลยืนยัน (ดูโฟลเดอร์สแปมด้วย) → กดลิงก์ → เข้าสู่ระบบได้
3. เข้า `/admin/` ด้วยบัญชี superuser ได้

ถ้าหน้าเว็บขึ้น "Something went wrong" ให้ดูแท็บ Web → **Error log** (ลิงก์ในหัวข้อ Log files)

| อาการ | สาเหตุที่พบบ่อย |
|---|---|
| `DisallowedHost` / Bad Request (400) | `DJANGO_ALLOWED_HOSTS` ใน `.env` สะกดผิด |
| หน้าเว็บไม่มีสี | ยังไม่ได้ `collectstatic` หรือ path ของ static mapping ผิด |
| CSRF verification failed (403) | `DJANGO_CSRF_TRUSTED_ORIGINS` ต้องขึ้นต้นด้วย `https://` |
| ส่งอีเมลไม่ได้ / SMTPAuthenticationError | ใช้รหัส Gmail ปกติแทน App Password หรือยังไม่เปิด 2-Step Verification |
| `database is locked` / `disk I/O error` | ลืมตั้ง `SQLITE_WAL=False` |
| ModuleNotFoundError | ช่อง Virtualenv ในแท็บ Web ยังไม่ได้ตั้ง |

---

## 7. อัปเดตเว็บครั้งถัดไป

หลังจาก push โค้ดใหม่ขึ้น GitHub แล้ว เปิด Bash console:

```bash
workon bedcare
cd ~/bedcare
git pull
pip install -r requirements.txt
python manage.py migrate
python manage.py collectstatic --noinput
```
แล้วกด **Reload** ในแท็บ Web

---

## ข้อจำกัดบัญชีฟรีที่ต้องรู้

- **ไม่มี Scheduled task** สำหรับบัญชีฟรีที่สมัครหลัง 15 ม.ค. 2026 → Dashboard คำนวณการเตือนทุกครั้งที่เปิดหน้าอยู่แล้ว
  ส่วนอีเมลเตือนนัด ให้สาธิตตอนนำเสนอด้วยการรันเองใน console: `python manage.py send_reminders --email`
- พื้นที่ 512 MB, CPU 100 วินาทีต่อวัน
- เว็บจะหยุดถ้าไม่ล็อกอินนาน ระบบส่งอีเมลเตือนก่อน → **เข้าไปกด "Run until 3 months from today" ในแท็บ Web ก่อนวันนำเสนอ**
