"""
Tests de la prise de rendez-vous côté patient (étape 4).

    python manage.py test AppointmentApp
"""

import shutil
import tempfile
from datetime import date, datetime, time, timedelta

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from AccountApp.models import Doctor, Patient, Specialty

from .models import Appointment
from .rules import MAX_DAYS_AHEAD, WORKING_DAYS, available_slots, day_slots

PASSWORD = 'Test12345!'
MEDIA_TMP = tempfile.mkdtemp()


def next_working_day(min_days=2):
    """Premier jour ouvré à au moins min_days jours d'aujourd'hui."""
    day = timezone.localdate() + timedelta(days=min_days)
    while day.weekday() not in WORKING_DAYS:
        day += timedelta(days=1)
    return day


def at(day, hour, minute=0):
    """Datetime « aware » dans le fuseau du cabinet."""
    return timezone.make_aware(datetime.combine(day, time(hour, minute)))


@override_settings(MEDIA_ROOT=MEDIA_TMP)
class PatientAppointmentTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cardio = Specialty.objects.create(name='Cardiologie')
        cls.doctor = Doctor.objects.create_user(
            username='dr.a', password=PASSWORD, first_name='Ahmed', last_name='Ben Ali',
            license_number='100001', phone='22000000',
        )
        cls.doctor.specialties.add(cardio)
        cls.doctor2 = Doctor.objects.create_user(
            username='dr.b', password=PASSWORD, first_name='Sarah', last_name='Trabelsi',
            license_number='100002', phone='22000001',
        )
        cls.patient = Patient.objects.create_user(
            username='p1', password=PASSWORD, first_name='Ali', last_name='Mansouri',
            national_id='11111111', phone='55000000', birth_date=date(1990, 1, 1),
        )
        cls.other = Patient.objects.create_user(
            username='p2', password=PASSWORD, first_name='Lina', last_name='Gharbi',
            national_id='22222222', phone='55000001', birth_date=date(1992, 2, 2),
        )
        cls.day = next_working_day()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TMP, ignore_errors=True)

    def setUp(self):
        self.client.force_login(self.patient)

    def book(self, doctor=None, day=None, slot='09:00', reason='Contrôle annuel'):
        return self.client.post(reverse('appointment_create'), {
            'doctor': (doctor or self.doctor).pk,
            'day': (day or self.day).isoformat(),
            'slot': slot,
            'reason': reason,
        })

    def make(self, start, patient=None, doctor=None, status=Appointment.Status.PENDING, duration=30):
        # objects.create ne lance pas clean() : utile pour créer des RDV passés
        return Appointment.objects.create(
            doctor=doctor or self.doctor, patient=patient or self.other,
            appointment_date=start, duration_minutes=duration, status=status, reason='Test',
        )

    # ----- Accès -----

    def test_anonymous_is_sent_to_login(self):
        self.client.logout()
        url = reverse('appointment_create')
        self.assertRedirects(self.client.get(url), f"{reverse('login')}?next={url}")

    def test_doctor_cannot_book(self):
        self.client.force_login(self.doctor)
        self.assertEqual(self.client.get(reverse('appointment_create')).status_code, 403)
        self.assertEqual(self.client.get(reverse('appointment_list')).status_code, 403)

    # ----- Prise de rendez-vous -----

    def test_form_shows_free_slots(self):
        response = self.client.get(reverse('appointment_create'), {
            'doctor': self.doctor.pk, 'day': self.day.isoformat(),
        })
        self.assertEqual(len(response.context['slots']), 20)   # 8h → 18h, toutes les 30 min
        self.assertContains(response, 'value="09:00"')

    def test_booking_creates_pending_appointment_for_logged_patient(self):
        response = self.book()
        appointment = Appointment.objects.get()
        self.assertRedirects(response, reverse('appointment_detail', args=[appointment.pk]))
        self.assertEqual(appointment.patient, self.patient)
        self.assertEqual(appointment.status, Appointment.Status.PENDING)
        self.assertEqual(appointment.duration_minutes, 30)
        self.assertEqual(appointment.appointment_date, at(self.day, 9))

    def test_patient_field_cannot_be_forced(self):
        self.client.post(reverse('appointment_create'), {
            'doctor': self.doctor.pk, 'day': self.day.isoformat(), 'slot': '09:00',
            'reason': 'Contrôle annuel', 'patient': self.other.pk,
        })
        self.assertEqual(Appointment.objects.get().patient, self.patient)

    def test_reason_is_required(self):
        response = self.book(reason='  ')
        self.assertIn('reason', response.context['form'].errors)
        self.assertFalse(Appointment.objects.exists())

    # ----- Conflits -----

    def test_slot_taken_by_another_patient(self):
        self.make(at(self.day, 9))
        response = self.book(slot='09:00')
        self.assertIn('slot', response.context['form'].errors)
        self.assertEqual(Appointment.objects.count(), 1)

    def test_overlap_with_longer_appointment(self):
        self.make(at(self.day, 9), duration=45)          # 09:00 → 09:45
        self.assertIn('slot', self.book(slot='09:30').context['form'].errors)
        self.assertEqual(self.book(slot='10:00').status_code, 302)

    def test_cancelled_appointment_frees_overlapping_slots(self):
        self.make(at(self.day, 9), duration=45, status=Appointment.Status.CANCELLED)
        self.assertEqual(self.book(slot='09:30').status_code, 302)

    def test_exact_time_of_cancelled_appointment_stays_blocked(self):
        # UniqueConstraint(doctor, appointment_date) de l'énoncé : même annulé
        self.make(at(self.day, 9), status=Appointment.Status.CANCELLED)
        self.assertIn('slot', self.book(slot='09:00').context['form'].errors)

    def test_patient_cannot_be_in_two_places(self):
        self.make(at(self.day, 9), patient=self.patient, doctor=self.doctor2)
        self.assertIn('slot', self.book(slot='09:00').context['form'].errors)

    def test_available_slots_exclude_taken_ones(self):
        self.make(at(self.day, 9))
        slots = available_slots(self.doctor, self.day)
        self.assertNotIn(at(self.day, 9), slots)
        self.assertEqual(len(slots), len(day_slots(self.day)) - 1)

    # ----- Règles de date -----

    def test_past_slot_refused(self):
        yesterday = timezone.localdate() - timedelta(days=1)
        self.assertIn('slot', self.book(day=yesterday).context['form'].errors)

    def test_sunday_and_out_of_hours_refused(self):
        sunday = self.day + timedelta(days=(6 - self.day.weekday()))
        self.assertIn('slot', self.book(day=sunday).context['form'].errors)
        self.assertIn('slot', self.book(slot='07:30').context['form'].errors)
        self.assertIn('slot', self.book(slot='17:45').context['form'].errors)

    def test_too_far_in_the_future_refused(self):
        far = timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD + 7)
        while far.weekday() not in WORKING_DAYS:
            far += timedelta(days=1)
        self.assertIn('slot', self.book(day=far).context['form'].errors)

    # ----- Consultation -----

    def test_list_splits_upcoming_and_past(self):
        future = self.make(at(self.day, 10), patient=self.patient)
        past = self.make(timezone.now() - timedelta(days=3), patient=self.patient)
        self.make(at(self.day, 11))                      # RDV d'un autre patient
        response = self.client.get(reverse('appointment_list'))
        self.assertEqual(response.context['upcoming'], [future])
        self.assertEqual(list(response.context['past']), [past])

    def test_cannot_see_other_patient_appointment(self):
        foreign = self.make(at(self.day, 10))
        self.assertEqual(self.client.get(reverse('appointment_detail', args=[foreign.pk])).status_code, 404)

    # ----- Annulation -----

    def test_cancel_flow(self):
        appointment = self.make(at(self.day, 10), patient=self.patient)
        url = reverse('appointment_cancel', args=[appointment.pk])
        self.assertContains(self.client.get(url), 'Annuler ce rendez-vous ?')
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.PENDING)   # GET n'annule pas

        self.assertRedirects(self.client.post(url), reverse('appointment_list'))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.CANCELLED)

    def test_cancel_refused_less_than_24h_before(self):
        appointment = self.make(timezone.now() + timedelta(hours=5), patient=self.patient)
        self.client.post(reverse('appointment_cancel', args=[appointment.pk]))
        appointment.refresh_from_db()
        self.assertEqual(appointment.status, Appointment.Status.PENDING)

    def test_cannot_cancel_other_patient_appointment(self):
        foreign = self.make(at(self.day, 10))
        self.assertEqual(self.client.post(reverse('appointment_cancel', args=[foreign.pk])).status_code, 404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.status, Appointment.Status.PENDING)

    # ----- Ordonnance -----

    def test_prescription_download_is_private(self):
        appointment = self.make(timezone.now() - timedelta(days=1), patient=self.patient)
        url = reverse('appointment_prescription', args=[appointment.pk])
        self.assertEqual(self.client.get(url).status_code, 404)          # pas encore de fichier

        appointment.prescription = SimpleUploadedFile('o.pdf', b'%PDF-1.4 test', content_type='application/pdf')
        appointment.save()
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b''.join(response.streaming_content), b'%PDF-1.4 test')
        response.close()

        self.client.force_login(self.other)
        self.assertEqual(self.client.get(url).status_code, 404)
