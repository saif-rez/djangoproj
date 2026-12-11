"""
Tests de l'authentification (lancés sur une base de test temporaire :
la base db.sqlite3 n'est jamais modifiée).

    python manage.py test AccountApp
"""

from datetime import date

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Doctor, Patient, Specialty

PASSWORD = 'Test12345!'


class AuthTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.doctor = Doctor.objects.create_user(
            username='dr.test', password=PASSWORD,
            first_name='Test', last_name='Docteur',
            license_number='111111', phone='22000000',
        )
        cls.patient = Patient.objects.create_user(
            username='patient.test', password=PASSWORD,
            first_name='Test', last_name='Patient',
            national_id='11111111', phone='22000001', birth_date=date(1990, 1, 1),
        )
        cls.admin = get_user_model().objects.create_superuser(
            username='admin.test', password=PASSWORD,
        )

    def signup_data(self, **overrides):
        data = {
            'username': 'nouveau', 'first_name': 'Nadia', 'last_name': 'Ben Salah',
            'email': 'nadia@example.com', 'national_id': '12345678',
            'phone': '98765432', 'birth_date': '1995-05-20',
            'password1': PASSWORD, 'password2': PASSWORD,
        }
        data.update(overrides)
        return data

    # ----- Connexion : redirection selon le rôle -----

    def login_and_follow(self, username):
        response = self.client.post(reverse('login'), {'username': username, 'password': PASSWORD})
        self.assertRedirects(response, reverse('dashboard'), fetch_redirect_response=False)
        return self.client.get(reverse('dashboard'))

    def test_patient_redirected_to_patient_space(self):
        self.assertRedirects(self.login_and_follow('patient.test'), reverse('patient_dashboard'))

    def test_doctor_redirected_to_doctor_space(self):
        self.assertRedirects(self.login_and_follow('dr.test'), reverse('doctor_dashboard'))

    def test_admin_redirected_to_admin(self):
        self.assertRedirects(self.login_and_follow('admin.test'), reverse('admin:index'))

    def test_wrong_password_shows_error(self):
        response = self.client.post(reverse('login'), {'username': 'patient.test', 'password': 'faux'})
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['form'].non_field_errors())

    def test_next_parameter_is_respected(self):
        url = reverse('login') + '?next=' + reverse('patient_dashboard')
        response = self.client.post(url, {
            'username': 'patient.test', 'password': PASSWORD, 'next': reverse('patient_dashboard'),
        })
        self.assertRedirects(response, reverse('patient_dashboard'))

    # ----- Protection des pages privées -----

    def test_anonymous_redirected_to_login(self):
        for name in ('dashboard', 'patient_dashboard', 'doctor_dashboard'):
            response = self.client.get(reverse(name))
            self.assertRedirects(response, f"{reverse('login')}?next={reverse(name)}")

    def test_patient_cannot_open_doctor_space(self):
        self.client.force_login(self.patient)
        self.assertEqual(self.client.get(reverse('doctor_dashboard')).status_code, 403)

    def test_doctor_cannot_open_patient_space(self):
        self.client.force_login(self.doctor)
        self.assertEqual(self.client.get(reverse('patient_dashboard')).status_code, 403)

    # ----- Déconnexion -----

    def test_logout_requires_post_and_ends_session(self):
        self.client.force_login(self.patient)
        self.assertEqual(self.client.get(reverse('logout')).status_code, 405)
        response = self.client.post(reverse('logout'))
        self.assertRedirects(response, reverse('home'))
        self.assertNotIn('_auth_user_id', self.client.session)

    # ----- Inscription patient -----

    def test_signup_creates_patient_and_logs_in(self):
        response = self.client.post(reverse('register'), self.signup_data())
        self.assertRedirects(response, reverse('patient_dashboard'))
        patient = Patient.objects.get(username='nouveau')
        self.assertTrue(patient.check_password(PASSWORD))      # mot de passe chiffré
        self.assertFalse(Doctor.objects.filter(pk=patient.pk).exists())
        self.assertEqual(int(self.client.session['_auth_user_id']), patient.pk)

    def test_signup_rejects_username_of_a_doctor(self):
        response = self.client.post(reverse('register'), self.signup_data(username='DR.TEST'))
        self.assertEqual(response.status_code, 200)
        self.assertIn('username', response.context['form'].errors)

    def test_signup_applies_model_validators(self):
        response = self.client.post(reverse('register'), self.signup_data(
            national_id='123', phone='abc', birth_date='2999-01-01',
        ))
        errors = response.context['form'].errors
        for field in ('national_id', 'phone', 'birth_date'):
            self.assertIn(field, errors)
        self.assertFalse(Patient.objects.filter(username='nouveau').exists())

    def test_signup_rejects_duplicate_national_id(self):
        response = self.client.post(reverse('register'), self.signup_data(national_id='11111111'))
        self.assertIn('national_id', response.context['form'].errors)

    def test_authenticated_user_skips_login_and_signup(self):
        self.client.force_login(self.patient)
        self.assertRedirects(self.client.get(reverse('login')), reverse('dashboard'), fetch_redirect_response=False)
        self.assertRedirects(self.client.get(reverse('register')), reverse('dashboard'), fetch_redirect_response=False)


class DoctorPagesTests(TestCase):
    """Étape 3 : liste des médecins, profil, spécialités, accueil dynamique."""

    @classmethod
    def setUpTestData(cls):
        cls.cardio = Specialty.objects.create(name='Cardiologie')
        cls.dermato = Specialty.objects.create(name='Dermatologie')
        cls.empty = Specialty.objects.create(name='Neurologie')

        def make(username, first, last, license, specialties, active=True):
            doctor = Doctor.objects.create_user(
                username=username, password=PASSWORD, first_name=first, last_name=last,
                license_number=license, phone='22000000', is_active=active,
            )
            doctor.specialties.set(specialties)
            return doctor

        cls.ahmed = make('dr.a', 'Ahmed', 'Ben Ali', '100001', [cls.cardio])
        cls.sarah = make('dr.s', 'Sarah', 'Trabelsi', '100002', [cls.dermato])
        cls.amira = make('dr.m', 'Amira', 'Mansour', '100003', [cls.cardio, cls.dermato])
        cls.inactive = make('dr.x', 'Ancien', 'Inactif', '100004', [cls.cardio], active=False)

    def names(self, response):
        return sorted(d.last_name for d in response.context['page'])

    def test_list_shows_only_active_doctors(self):
        response = self.client.get(reverse('doctor_list'))
        self.assertEqual(self.names(response), ['Ben Ali', 'Mansour', 'Trabelsi'])

    def test_filter_by_specialty(self):
        response = self.client.get(reverse('doctor_list'), {'specialite': self.cardio.pk})
        self.assertEqual(self.names(response), ['Ben Ali', 'Mansour'])
        self.assertEqual(response.context['selected_specialty'], self.cardio)

    def test_invalid_specialty_is_ignored(self):
        response = self.client.get(reverse('doctor_list'), {'specialite': 'abc'})
        self.assertEqual(len(self.names(response)), 3)

    def test_search_by_name_and_specialty_without_duplicates(self):
        response = self.client.get(reverse('doctor_list'), {'q': 'mansour'})
        self.assertEqual(self.names(response), ['Mansour'])
        # Amira a 2 spécialités : elle ne doit apparaître qu'une fois (distinct)
        response = self.client.get(reverse('doctor_list'), {'q': 'logie'})
        self.assertEqual(self.names(response), ['Ben Ali', 'Mansour', 'Trabelsi'])

    def test_filter_and_search_combined(self):
        response = self.client.get(reverse('doctor_list'), {'specialite': self.dermato.pk, 'q': 'sarah'})
        self.assertEqual(self.names(response), ['Trabelsi'])

    def test_detail_page_and_colleagues(self):
        response = self.client.get(reverse('doctor_detail', args=[self.ahmed.pk]))
        self.assertContains(response, 'Dr Ahmed Ben Ali')
        self.assertContains(response, '100001')
        self.assertEqual([d.pk for d in response.context['colleagues']], [self.amira.pk])

    def test_detail_404_for_inactive_or_unknown_doctor(self):
        self.assertEqual(self.client.get(reverse('doctor_detail', args=[self.inactive.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('doctor_detail', args=[99999])).status_code, 404)

    def test_specialty_list_counts_active_doctors_only(self):
        response = self.client.get(reverse('specialty_list'))
        counts = {s.name: s.doctor_count for s in response.context['specialties']}
        self.assertEqual(counts, {'Cardiologie': 2, 'Dermatologie': 2, 'Neurologie': 0})

    def test_home_is_dynamic(self):
        response = self.client.get(reverse('home'))
        self.assertContains(response, 'Neurologie')
        self.assertContains(response, 'Dr Sarah Trabelsi')
        self.assertNotContains(response, 'Inactif')
        self.assertEqual(response.context['doctor_total'], 3)

    def test_doctor_list_query_count_is_constant(self):
        # Pas de problème N+1 : 4 requêtes (total, spécialités, médecins de
        # la page, leurs spécialités), quel que soit le nombre de médecins.
        with self.assertNumQueries(4):
            self.client.get(reverse('doctor_list'))
        extra = Doctor.objects.create_user(
            username='dr.y', password=PASSWORD, first_name='Yasmine', last_name='Zid',
            license_number='100005', phone='22000000',
        )
        extra.specialties.set([self.cardio, self.dermato])
        with self.assertNumQueries(4):
            self.client.get(reverse('doctor_list'))
