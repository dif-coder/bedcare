# BedCare

เว็บแอปช่วยผู้ดูแลผู้ป่วยติดเตียง: บันทึกการดูแลประจำวัน เตือนพลิกตัว นัดหมอ และแบ่งข้อมูลกับผู้ดูแลร่วม/แพทย์

- **Frontend:** HTML + Django Templates, CSS เขียนเอง (Mobile-first), JavaScript (Vanilla)
- **Backend:** Python + Django · **Database:** SQLite · **เก็บโค้ด:** GitHub

> BedCare ช่วยจดบันทึกและเตือน ไม่ใช่การวินิจฉัยโรค ข้อความเตือนทุกข้อแนะนำให้ปรึกษาแพทย์

## โครงสร้าง (8 app, 43 ตาราง)

| App | ตาราง | หน้าที่ |
|---|---|---|
| `accounts` | users, user_tokens, login_attempts, consents | สมัคร ยืนยันอีเมล เข้าสู่ระบบ (อีเมลหรือเบอร์โทร) ลืมรหัสผ่าน โปรไฟล์ ลบบัญชี |
| `patients` | patients, patient_conditions, patient_allergies, patient_equipment, emergency_contacts, patient_caregivers, invitations, patient_professional_access | Step form เพิ่มผู้ป่วย โปรไฟล์ การ์ดฉุกเฉิน เชิญผู้ดูแลร่วม |
| `carelogs` | care_settings, turning_logs, meal_logs, fluid_logs, excretion_logs, hygiene_logs, daily_notes, checklist_templates, checklist_items, handovers | Daily Dashboard ปุ่มลัด Timeline เช็กลิสต์ ตั้งค่าการเตือน |
| `appointments` | facilities, doctors, appointments, appointment_prep_items, appointment_reminders | รายการนัด เพิ่มนัด (เตือนนัดชน) บันทึกผล เลื่อน/ยกเลิก วิดเจ็ตนัดถัดไป |
| `clinical` | medications, medication_schedules, medication_logs, vital_signs, professional_alert_rules, pressure_wounds, wound_assessments | (มี model + Admin แล้ว หน้าเว็บอยู่ในขั้นถัดไป) |
| `professionals` | professional_profiles, recommendation_templates | Admin อนุมัติ/ปฏิเสธแพทย์ |
| `communication` | recommendations, recommendation_acks, questions, question_messages | คำแนะนำแพทย์ปักหมุดบน Dashboard |
| `core` | attachments, notifications, audit_logs | `permissions.py` ตรวจสิทธิ์กลาง, ดาวน์โหลดไฟล์แบบตรวจสิทธิ์, กล่องแจ้งเตือน |

### ความปลอดภัย
- ทุก view ที่มี `patient_id` เรียก `core.permissions.get_patient_or_404(user, patient_id, action)` — ไม่มีสิทธิ์ได้ 404
- รหัสผ่าน hash ด้วย Argon2 · ขั้นต่ำ 8 ตัว มีตัวอักษรและตัวเลข · ล็อกอินผิด 5 ครั้งใน 15 นาทีถูกพัก
- ลิงก์ยืนยันอีเมล/คำเชิญ เก็บแค่ SHA-256 ใช้ได้ครั้งเดียว มีวันหมดอายุ
- ไฟล์ใน `media/` ไม่เปิดเป็น URL สาธารณะ ต้องโหลดผ่าน view ที่ตรวจสิทธิ์
- แพทย์เปิดดูข้อมูล → บันทึก `audit_logs` ทุกครั้ง · ตารางบันทึกใช้ soft delete

## ติดตั้งและรัน (Windows)

```powershell
git clone <url ของ repo>
cd bedcare
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env          # แล้วแก้ DJANGO_SECRET_KEY
python manage.py migrate
python manage.py seed_demo      # ข้อมูลตัวอย่าง (ไม่บังคับ)
python manage.py createsuperuser
python manage.py runserver
```

เปิด http://127.0.0.1:8000 — อีเมลยืนยันจะแสดงในหน้าต่าง runserver (console email backend)

บัญชีตัวอย่างจาก `seed_demo` (รหัสผ่านอยู่ใน `core/management/commands/seed_demo.py`):
`caregiver@demo.bedcare.test` (ผู้ดูแลหลัก), `helper@demo.bedcare.test` (ผู้ดูแลร่วม), `doctor@demo.bedcare.test` (แพทย์ approved)

## งานเบื้องหลัง

```powershell
python manage.py send_reminders   # ส่งแจ้งเตือนนัด + ตั้งนัดที่เลยเวลาเป็น missed (--email เพื่อส่งอีเมลด้วย)
python manage.py check_alerts     # ตรวจกฎเตือน แล้วสร้างแจ้งเตือนในกล่องกระดิ่ง
```

ถ้า host ไม่มีตัวตั้งเวลา Dashboard จะคำนวณสถานะเตือนทุกครั้งที่เปิดหน้าอยู่แล้ว

## เทสต์

```powershell
python manage.py test
```

## Deploy (PythonAnywhere)

คู่มือละเอียดทีละขั้น: [docs/DEPLOY_PYTHONANYWHERE.md](docs/DEPLOY_PYTHONANYWHERE.md)

1. push โค้ดขึ้น GitHub branch `main`
2. Bash console: `git clone` → สร้าง virtualenv → `pip install -r requirements.txt`
3. สร้าง `.env` บนเซิร์ฟเวอร์ (SECRET_KEY ใหม่, `DJANGO_DEBUG=False`, ALLOWED_HOSTS, CSRF_TRUSTED_ORIGINS, รหัสอีเมล)
4. `python manage.py migrate` · `createsuperuser` · `collectstatic`
5. แท็บ Web: WSGI ชี้ `bedcare.settings` และ map เฉพาะ `/static/` → `staticfiles/` (ห้าม map `/media/`)
6. อัปเดตครั้งถัดไป: `git pull` → `migrate` → `collectstatic` → Reload

## สถานะงาน

- [x] ขั้น 1–2: โปรเจกต์ + Custom User + accounts (สมัคร ยืนยันอีเมล ล็อกอิน รีเซ็ตรหัส)
- [ ] ขั้น 3: deploy ขึ้น PythonAnywhere
- [x] ขั้น 4: patients + core/permissions.py
- [x] ขั้น 5: carelogs (พลิกตัว น้ำ อาหาร ขับถ่าย ความสะอาด Timeline เช็กลิสต์)
- [x] ขั้น 6: appointments (เพิ่มนัด รายการ วิดเจ็ตนัดถัดไป บันทึกผล เลื่อน/ยกเลิก)
- [ ] ขั้น 7: professionals + communication (สมัครแพทย์ เชิญแพทย์ เขียนคำแนะนำ ถาม-ตอบ) — Admin อนุมัติพร้อมแล้ว
- [ ] ขั้น 8: clinical (ยา สัญญาณชีพ+กราฟ แผลกดทับ), FullCalendar, Chart.js, ส่งเวร, .ics
