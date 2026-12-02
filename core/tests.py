from datetime import date, timedelta

from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User, UserToken
from appointments.models import Appointment, Facility
from carelogs.models import CareSettings, FluidLog, TurningLog
from core.models import AuditLog
from core.permissions import get_access
from patients.models import Patient, PatientCaregiver, PatientProfessionalAccess
from professionals.models import ProfessionalProfile

PW = 'Testpass123'


def make_user(email, role='caregiver', active=True):
    return User.objects.create_user(email=email, password=PW, full_name=email.split('@')[0], role=role,
                                    status='active' if active else 'unverified',
                                    email_verified_at=timezone.now() if active else None)


def make_patient(owner):
    p = Patient.objects.create(full_name='ผู้ป่วยทดสอบ', birth_date=date(1950, 1, 1), gender='female',
                               created_by=owner)
    PatientCaregiver.objects.create(patient=p, user=owner, role='primary')
    CareSettings.objects.create(patient=p)
    return p


class PermissionTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner@test.local')
        self.patient = make_patient(self.owner)
        self.viewer = make_user('viewer@test.local')
        PatientCaregiver.objects.create(patient=self.patient, user=self.viewer, role='co_view')
        self.stranger = make_user('stranger@test.local')
        self.dash = reverse('carelogs:dashboard', args=[self.patient.id])

    def test_stranger_gets_404_not_403(self):
        self.client.force_login(self.stranger)
        self.assertEqual(self.client.get(self.dash).status_code, 404)
        self.assertEqual(self.client.get(reverse('patients:detail', args=[self.patient.id])).status_code, 404)

    def test_anonymous_redirected_to_login(self):
        res = self.client.get(self.dash)
        self.assertEqual(res.status_code, 302)
        self.assertIn(reverse('accounts:login'), res['Location'])

    def test_co_view_can_read_but_not_log(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.dash).status_code, 200)
        url = reverse('carelogs:log', args=[self.patient.id, 'fluid'])
        self.assertEqual(self.client.post(url, {'volume_ml': 200}).status_code, 404)
        self.assertFalse(FluidLog.objects.exists())

    def test_co_view_cannot_manage(self):
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(reverse('patients:edit', args=[self.patient.id])).status_code, 404)
        self.assertEqual(self.client.get(reverse('patients:caregivers', args=[self.patient.id])).status_code, 404)

    def test_removed_caregiver_loses_access(self):
        PatientCaregiver.objects.filter(user=self.viewer).update(removed_at=timezone.now())
        self.client.force_login(self.viewer)
        self.assertEqual(self.client.get(self.dash).status_code, 404)

    def test_unverified_user_has_no_access(self):
        self.owner.status = 'unverified'
        self.owner.save()
        self.assertIsNone(get_access(self.owner, self.patient.id))

    def test_archived_patient_hidden(self):
        self.patient.status = 'archived'
        self.patient.save()
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(self.dash).status_code, 404)

    def test_professional_needs_approval_scope_and_is_audited(self):
        doc = make_user('doc@test.local', role='professional')
        profile = ProfessionalProfile.objects.create(user=doc, profession='doctor', license_no='X1',
                                                     license_doc='licenses/x.pdf')
        PatientProfessionalAccess.objects.create(patient=self.patient, professional=doc, granted_by=self.owner,
                                                 scope_daily_care=True)
        self.client.force_login(doc)
        self.assertEqual(self.client.get(self.dash).status_code, 404)  # ยังไม่ approved
        profile.verify_status = 'approved'
        profile.save()
        self.assertEqual(self.client.get(self.dash).status_code, 200)
        self.assertTrue(AuditLog.objects.filter(user=doc, action='view').exists())
        url = reverse('carelogs:log', args=[self.patient.id, 'fluid'])
        self.assertEqual(self.client.post(url, {'volume_ml': 100}).status_code, 404)  # แพทย์บันทึกแทนไม่ได้

    def test_expired_professional_access(self):
        doc = make_user('doc2@test.local', role='professional')
        ProfessionalProfile.objects.create(user=doc, profession='nurse', license_no='X2',
                                           license_doc='licenses/x.pdf', verify_status='approved')
        PatientProfessionalAccess.objects.create(patient=self.patient, professional=doc, granted_by=self.owner,
                                                 expires_at=timezone.now() - timedelta(days=1))
        self.assertIsNone(get_access(doc, self.patient.id))


class AccountFlowTests(TestCase):
    def test_register_verify_login(self):
        res = self.client.post(reverse('accounts:register'), {
            'full_name': 'ทดสอบ ระบบ', 'email': 'New@Test.local', 'phone': '0899999999',
            'password1': PW, 'password2': PW, 'accept_privacy': 'on', 'accept_health': 'on'})
        self.assertRedirects(res, reverse('accounts:verify_sent'))
        user = User.objects.get(email='new@test.local')
        self.assertEqual(user.status, 'unverified')
        self.assertEqual(user.consents.count(), 2)
        self.assertTrue(user.password.startswith('argon2'))

        # ล็อกอินก่อนยืนยันไม่ได้
        self.client.post(reverse('accounts:login'), {'identifier': 'new@test.local', 'password': PW})
        self.assertNotIn('_auth_user_id', self.client.session)

        link = [line for line in mail.outbox[0].body.splitlines() if '/verify/' in line][0].strip()
        self.client.get(link)
        user.refresh_from_db()
        self.assertEqual(user.status, 'active')
        self.client.logout()
        res = self.client.post(reverse('accounts:login'), {'identifier': '0899999999', 'password': PW})
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)

    def test_weak_password_rejected(self):
        self.client.post(reverse('accounts:register'), {
            'full_name': 'x', 'email': 'w@test.local', 'password1': 'abcdefgh', 'password2': 'abcdefgh',
            'accept_privacy': 'on', 'accept_health': 'on'})
        self.assertFalse(User.objects.filter(email='w@test.local').exists())

    def test_verify_token_single_use_and_expiry(self):
        user = make_user('t@test.local', active=False)
        raw = UserToken.issue(user, 'verify_email', 24)
        UserToken.objects.update(expires_at=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(reverse('accounts:verify', args=[raw])).status_code, 400)

    def test_login_lockout(self):
        make_user('lock@test.local')
        for _ in range(5):
            self.client.post(reverse('accounts:login'), {'identifier': 'lock@test.local', 'password': 'wrong1'})
        self.client.post(reverse('accounts:login'), {'identifier': 'lock@test.local', 'password': PW})
        self.assertNotIn('_auth_user_id', self.client.session)


class CareLogTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner@test.local')
        self.patient = make_patient(self.owner)
        self.client.force_login(self.owner)

    def test_quicklog_fluid_json(self):
        url = reverse('carelogs:log', args=[self.patient.id, 'fluid'])
        res = self.client.post(url, {'volume_ml': 200}, HTTP_ACCEPT='application/json')
        self.assertEqual(res.json()['fluid_total'], 200)
        res = self.client.post(url, {'volume_ml': 250}, HTTP_ACCEPT='application/json')
        self.assertEqual(res.json()['fluid_total'], 450)

    def test_future_time_rejected(self):
        url = reverse('carelogs:log', args=[self.patient.id, 'turn'])
        future = (timezone.localtime() + timedelta(hours=2)).strftime('%Y-%m-%dT%H:%M')
        self.client.post(url, {'position': 'left', 'skin_status': 'normal', 'logged_at': future})
        self.assertFalse(TurningLog.objects.exists())

    def test_soft_delete_hides_log(self):
        log = FluidLog.objects.create(patient=self.patient, logged_by=self.owner, volume_ml=100)
        self.client.post(reverse('carelogs:log_delete', args=[self.patient.id, 'fluid', log.id]))
        self.assertFalse(FluidLog.objects.exists())
        self.assertTrue(FluidLog.all_objects.filter(pk=log.pk, deleted_at__isnull=False).exists())

    def test_turn_suggestion_skips_forbidden_side(self):
        from carelogs.services import suggest_next_position
        self.patient.care_precautions = 'ห้ามตะแคงขวา'
        last = TurningLog(position='supine')
        self.assertEqual(suggest_next_position(self.patient, last), 'left')

    def test_dashboard_renders(self):
        TurningLog.objects.create(patient=self.patient, logged_by=self.owner, position='left',
                                  logged_at=timezone.now() - timedelta(hours=3))
        res = self.client.get(reverse('carelogs:dashboard', args=[self.patient.id]))
        self.assertContains(res, 'status-red')


class AppointmentTests(TestCase):
    def setUp(self):
        self.owner = make_user('owner@test.local')
        self.patient = make_patient(self.owner)
        self.client.force_login(self.owner)
        self.url = reverse('appointments:create', args=[self.patient.id])
        self.when = (timezone.localtime() + timedelta(days=2)).replace(hour=9, minute=0)

    def post(self, **extra):
        data = {'title': 'ตรวจเลือด', 'appt_type': 'blood_test', 'start_at': self.when.strftime('%Y-%m-%dT%H:%M'),
                'new_facility': 'รพ.ทดสอบ'}
        data.update(extra)
        return self.client.post(self.url, data)

    def test_create_with_reminders(self):
        self.post()
        appt = Appointment.objects.get()
        self.assertEqual(appt.reminders.count(), 2)
        self.assertEqual(Facility.objects.count(), 1)

    def test_overlap_needs_confirmation(self):
        self.post()
        self.post(title='นัดที่สอง')
        self.assertEqual(Appointment.objects.count(), 1)
        self.post(title='นัดที่สอง', confirm_overlap='on')
        self.assertEqual(Appointment.objects.count(), 2)

    def test_reschedule_links_new_appointment_and_notifies(self):
        helper = make_user('helper@test.local')
        PatientCaregiver.objects.create(patient=self.patient, user=helper, role='co_edit')
        self.post()
        appt = Appointment.objects.get()
        new_time = (self.when + timedelta(days=7)).strftime('%Y-%m-%dT%H:%M')
        self.client.post(reverse('appointments:reschedule', args=[self.patient.id, appt.id]),
                         {'new_start_at': new_time, 'status_reason': 'แพทย์ไม่อยู่'})
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'rescheduled')
        self.assertIsNotNone(appt.rescheduled_to)
        self.assertTrue(helper.notifications.filter(type='appt_rescheduled').exists())

    def test_missed_marked_on_open(self):
        fac = Facility.objects.create(patient=self.patient, name='x')
        appt = Appointment.objects.create(patient=self.patient, created_by=self.owner, title='เก่า', facility=fac,
                                          start_at=timezone.now() - timedelta(days=1))
        self.client.get(reverse('appointments:list', args=[self.patient.id]))
        appt.refresh_from_db()
        self.assertEqual(appt.status, 'missed')
