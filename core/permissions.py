"""ตัวตรวจสิทธิ์กลาง — เรียกต้นทุก view ที่มี patient_id

เกณฑ์ (ตามเอกสารออกแบบ):
1. ผู้ใช้ล็อกอินอยู่ บัญชี active และยืนยันอีเมลแล้ว
2. มีแถวใน patient_caregivers ที่ยังไม่ถูกถอด หรือเป็นแพทย์ approved ที่มีสิทธิ์ active และยังไม่หมดอายุ
3. บทบาท / ขอบเขต ครอบคลุม action
4. ไม่ผ่านข้อใด → 404 (ไม่บอกว่ามีผู้ป่วย ID นี้อยู่จริง)
5. ผ่านและเป็นแพทย์ → บันทึก audit_logs
"""

from dataclasses import dataclass

from django.http import Http404
from django.utils import timezone

# action ที่ใช้ได้
VIEW = 'view'                # โปรไฟล์และข้อมูลสุขภาพพื้นฐาน
DAILY_CARE = 'daily_care'    # อ่านบันทึกประจำวัน / นัดหมาย
VITALS = 'vitals'
MEDICATIONS = 'medications'
WOUNDS = 'wounds'
FILES = 'files'
LOG = 'log'                  # เพิ่ม / แก้ บันทึกและนัด
MANAGE = 'manage'            # แก้โปรไฟล์ เชิญ / ถอดผู้ดูแล ตั้งค่า

READ_ACTIONS = {VIEW, DAILY_CARE, VITALS, MEDICATIONS, WOUNDS, FILES}

PRO_SCOPE_FIELD = {
    VIEW: 'scope_profile',
    DAILY_CARE: 'scope_daily_care',
    VITALS: 'scope_vitals',
    MEDICATIONS: 'scope_medications',
    WOUNDS: 'scope_wounds',
    FILES: 'scope_files',
}

ROLE_ACTIONS = {
    'primary': READ_ACTIONS | {LOG, MANAGE},
    'co_edit': READ_ACTIONS | {LOG},
    'co_view': READ_ACTIONS,
}


@dataclass
class Access:
    kind: str              # 'caregiver' หรือ 'professional'
    role: str              # primary / co_edit / co_view / professional
    grant: object = None   # PatientCaregiver หรือ PatientProfessionalAccess

    def can(self, action):
        if self.kind == 'caregiver':
            return action in ROLE_ACTIONS.get(self.role, set())
        field = PRO_SCOPE_FIELD.get(action)
        return bool(field and getattr(self.grant, field))

    @property
    def can_log(self):
        return self.can(LOG)

    @property
    def can_manage(self):
        return self.can(MANAGE)


def user_is_usable(user):
    return (user.is_authenticated and user.is_active and user.deleted_at is None
            and user.status == 'active' and user.email_verified_at is not None)


def get_access(user, patient_id):
    """คืน Access ของ user ต่อผู้ป่วยคนนี้ หรือ None ถ้าไม่มีสิทธิ์"""
    from patients.models import PatientCaregiver, PatientProfessionalAccess

    if not user_is_usable(user):
        return None

    link = (PatientCaregiver.objects
            .filter(patient_id=patient_id, user=user, removed_at__isnull=True,
                    patient__status='active')
            .first())
    if link:
        return Access('caregiver', link.role, link)

    if user.is_verified_professional:
        now = timezone.now()
        grant = (PatientProfessionalAccess.objects
                 .filter(patient_id=patient_id, professional=user, status='active')
                 .order_by('-created_at').first())
        if grant:
            if grant.expires_at and grant.expires_at <= now:
                grant.status = 'expired'
                grant.save(update_fields=['status', 'updated_at'])
                return None
            return Access('professional', 'professional', grant)
    return None


def get_patient_or_404(user, patient_id, action=VIEW, request=None):
    """ดึงผู้ป่วยพร้อมตรวจสิทธิ์ ไม่ผ่าน → Http404 ผ่าน → patient.access ใช้ต่อใน template ได้"""
    from patients.models import Patient

    access = get_access(user, patient_id)
    if access is None or not access.can(action):
        raise Http404('ไม่พบข้อมูล')
    patient = Patient.objects.get(pk=patient_id)
    patient.access = access

    if access.kind == 'professional' and action in READ_ACTIONS:
        from core.utils import audit
        audit(request, user, 'view', 'patients', patient.id, patient=patient,
              new_values={'scope': action})
    return patient


def patients_for(user):
    """ผู้ป่วยที่ผู้ดูแลคนนี้ดูแลอยู่ (สำหรับเมนูสลับผู้ป่วย)"""
    from patients.models import Patient

    if not user_is_usable(user):
        return Patient.objects.none()
    return (Patient.objects
            .filter(caregiver_links__user=user, caregiver_links__removed_at__isnull=True, status='active')
            .distinct().order_by('full_name'))
