"""สร้างข้อมูลจำลองสำหรับทดลองและนำเสนอ (ข้อมูลสมมติทั้งหมด ไม่ใช่ผู้ป่วยจริง)

รัน:  python manage.py seed_demo
บัญชีที่สร้าง (รหัสผ่านเดียวกันทุกบัญชี: DEMO_PASSWORD ด้านล่าง)
  caregiver@demo.bedcare.test   ผู้ดูแลหลัก
  helper@demo.bedcare.test      ผู้ดูแลร่วม (บันทึกได้)
  doctor@demo.bedcare.test      แพทย์ที่อนุมัติแล้ว
"""

from datetime import date, datetime, time, timedelta

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from accounts.models import Consent, User
from appointments.models import Appointment, AppointmentPrepItem, Facility
from appointments.services import schedule_reminders
from carelogs.models import (CareSettings, ChecklistTemplate, DailyNote, ExcretionLog, FluidLog, HygieneLog,
                             MealLog, TurningLog)
from communication.models import Recommendation
from patients.models import (EmergencyContact, Patient, PatientAllergy, PatientCaregiver, PatientCondition,
                             PatientEquipment, PatientProfessionalAccess)
from professionals.models import ProfessionalProfile

DEMO_PASSWORD = 'BedCare2026'
DEMO_DOMAIN = 'demo.bedcare.test'


class Command(BaseCommand):
    help = 'สร้างบัญชีและผู้ป่วยจำลองสำหรับนำเสนอ (ลบข้อมูล demo เดิมก่อน)'

    def user(self, email, name, role='caregiver', phone=None):
        u = User.objects.create_user(email=email, password=DEMO_PASSWORD, full_name=name, role=role, phone=phone,
                                     status='active', email_verified_at=timezone.now())
        for ct in ('privacy_policy', 'health_data'):
            Consent.objects.create(user=u, consent_type=ct, policy_version='v1.0')
        return u

    @transaction.atomic
    def handle(self, *args, **opts):
        old = User.objects.filter(email__endswith='@' + DEMO_DOMAIN)
        Patient.objects.filter(created_by__in=old).delete()
        old.delete()

        now = timezone.now()
        care = self.user(f'caregiver@{DEMO_DOMAIN}', 'สมศรี ใจดี', phone='0811111111')
        helper = self.user(f'helper@{DEMO_DOMAIN}', 'มานพ ใจดี', phone='0822222222')
        doctor = self.user(f'doctor@{DEMO_DOMAIN}', 'พญ.วิภา รักษ์ดี', role='professional')
        ProfessionalProfile.objects.create(
            user=doctor, profession='doctor', license_no='DEMO-12345', workplace='โรงพยาบาลตัวอย่าง',
            license_doc=ContentFile(b'demo license', name='demo-license.txt'), verify_status='approved',
            reviewed_at=now)

        p = Patient.objects.create(
            full_name='คุณยายบุญมี (ตัวอย่าง)', birth_date=date(1945, 5, 12), gender='female', weight_kg=48,
            height_cm=152, bedridden_cause='หลอดเลือดสมองตีบ (ตัวอย่าง)', blood_type='O', dependency_level='full',
            diet_type='liquid', allergy_status='has', hospital_name='โรงพยาบาลตัวอย่าง', insurance_scheme='uc',
            hn='DEMO001', care_precautions='ห้ามตะแคงขวา เพราะมีแผลที่สะโพกขวา', created_by=care)
        PatientCaregiver.objects.create(patient=p, user=care, role='primary', relationship='child')
        PatientCaregiver.objects.create(patient=p, user=helper, role='co_edit', relationship='relative',
                                        invited_by=care)
        PatientProfessionalAccess.objects.create(patient=p, professional=doctor, granted_by=care,
                                                 scope_daily_care=True, scope_vitals=True)
        CareSettings.objects.create(patient=p, water_goal_ml=1500)
        for c in ('ความดันโลหิตสูง', 'เบาหวาน', 'โรคหลอดเลือดสมอง'):
            PatientCondition.objects.create(patient=p, name=c)
        PatientAllergy.objects.create(patient=p, allergy_type='drug', allergen='Penicillin', reaction='ผื่นขึ้น')
        PatientEquipment.objects.create(patient=p, equipment='feeding_tube')
        PatientEquipment.objects.create(patient=p, equipment='air_mattress')
        EmergencyContact.objects.create(patient=p, name='สมศรี ใจดี', relationship='ลูกสาว', phone='0811111111',
                                        call_order=1)
        EmergencyContact.objects.create(patient=p, name='มานพ ใจดี', relationship='หลาน', phone='0822222222',
                                        call_order=2)

        # บันทึกย้อนหลัง 2 วัน
        positions = ['left', 'supine', 'left', 'supine']
        for i in range(10):
            t = now - timedelta(hours=1, minutes=40) - timedelta(hours=2 * i)
            TurningLog.objects.create(patient=p, logged_by=care if i % 2 else helper, logged_at=t,
                                      position=positions[i % 4], skin_status='normal')
        for i, ml in enumerate([200, 150, 250, 200]):
            FluidLog.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(hours=1 + i * 2),
                                    volume_ml=ml)
        MealLog.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(hours=3), meal='lunch',
                               feeding_method='tube', tube_volume_ml=250, portion_eaten=100)
        ExcretionLog.objects.create(patient=p, logged_by=helper, logged_at=now - timedelta(hours=3),
                                    excretion_type='urine', method='diaper', urine_amount='normal',
                                    urine_color='light_yellow', diaper_changed=True)
        ExcretionLog.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(days=1, hours=2),
                                    excretion_type='stool', method='diaper', stool_type='normal', diaper_changed=True)
        HygieneLog.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(hours=5), activity='bath')
        HygieneLog.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(hours=5),
                                  activity='oral_care')
        DailyNote.objects.create(patient=p, logged_by=care, logged_at=now - timedelta(hours=4), pain_level=2,
                                 mood='calm', sleep='good')
        for i, title in enumerate(['ให้ยาเช้า', 'ให้ยาเย็น', 'ทำกายภาพ ขยับข้อ 15 นาที', 'ตรวจผิวหนังจุดกดทับ']):
            ChecklistTemplate.objects.create(patient=p, title=title, sort_order=i)

        hosp = Facility.objects.create(patient=p, name='โรงพยาบาลตัวอย่าง', department='อายุรกรรม',
                                       phone='021234567')
        appt = Appointment.objects.create(
            patient=p, created_by=care, title='ตรวจติดตามความดันและเบาหวาน', appt_type='doctor',
            start_at=timezone.make_aware(datetime.combine(timezone.localdate() + timedelta(days=3), time(9, 0))),
            facility=hosp, fasting_note='งดน้ำงดอาหารหลังเที่ยงคืน', transport='patient_shuttle',
            needs_wheelchair=True, companion=care)
        for text in ('บัตรประชาชน', 'สมุดนัด', 'ยาที่ทานอยู่ทั้งหมด'):
            AppointmentPrepItem.objects.create(appointment=appt, item_type='bring', text=text)
        AppointmentPrepItem.objects.create(appointment=appt, item_type='question',
                                           text='ควรปรับเวลาพลิกตัวตอนกลางคืนไหม')
        schedule_reminders(appt)

        Recommendation.objects.create(patient=p, professional=doctor, category='physio', priority='important',
                                      title='ขยับข้อวันละ 2 รอบ',
                                      body='ขยับข้อแขนขาทุกข้อ เช้า-เย็น รอบละ 10 ครั้ง ช่วยลดข้อติด',
                                      effective_until=timezone.localdate() + timedelta(days=30))

        self.stdout.write(self.style.SUCCESS(
            f'สร้างข้อมูลตัวอย่างแล้ว · ล็อกอิน caregiver@{DEMO_DOMAIN} / {DEMO_PASSWORD}'))
