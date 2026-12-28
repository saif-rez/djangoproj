
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from AppointmentApp.models import Appointment

from .forms import LoginForm, PatientSignUpForm
from .models import Doctor, Specialty
from .roles import doctor_required, is_admin, is_doctor, is_patient, patient_required


# ---------------------------------------------------------------------
# Requêtes communes (médecins et spécialités)
# ---------------------------------------------------------------------

def active_doctors():
    """Médecins actifs, triés par nom. prefetch_related charge toutes leurs
    spécialités en UNE requête supplémentaire (évite le problème N+1 :
    sinon une requête par médecin pour afficher ses spécialités)."""
    return (
        Doctor.objects
        .filter(is_active=True)
        .prefetch_related('specialties')
        .order_by('last_name', 'first_name')
    )


def specialties_with_counts():
    """Spécialités avec doctor_count : nombre de médecins actifs,
    calculé par la base (annotate + Count) en une seule requête."""
    return (
        Specialty.objects
        .annotate(doctor_count=Count('doctors', filter=Q(doctors__is_active=True), distinct=True))
        .order_by('name')
    )


def specialties_with_doctors():
    """Idem, avec en plus active_doctors : la liste des médecins actifs
    de chaque spécialité (Prefetch + to_attr, une requête de plus)."""
    return specialties_with_counts().prefetch_related(Prefetch(
        'doctors',
        queryset=Doctor.objects.filter(is_active=True).order_by('last_name', 'first_name'),
        to_attr='active_doctors',
    ))


# ---------------------------------------------------------------------
# Pages publiques
# ---------------------------------------------------------------------

HOME_DOCTORS_LIMIT = 4


def home(request):
    """Page d'accueil : spécialités et aperçu des médecins, lus depuis la base."""
    doctors = active_doctors()
    return render(request, 'home.html', {
        'specialties': specialties_with_doctors(),
        'doctors': doctors[:HOME_DOCTORS_LIMIT],
        'doctor_total': doctors.count(),
    })


def specialty_list(request):
    """Toutes les spécialités du cabinet, avec leurs médecins."""
    return render(request, 'doctors/specialty_list.html', {
        'specialties': specialties_with_doctors(),
    })


DOCTORS_PER_PAGE = 9


def doctor_list(request):
    """
    Liste des médecins, avec deux filtres combinables passés en GET
    (l'URL reste partageable, ex. /medecins/?specialite=2&q=ben) :
    - specialite : identifiant d'une spécialité ;
    - q          : recherche sur le prénom, le nom ou la spécialité.
    """
    doctors = active_doctors()
    specialties = specialties_with_counts()  # les filtres n'affichent que les compteurs

    # Filtre par spécialité (valeur ignorée si ce n'est pas un nombre)
    selected_specialty = None
    specialty_id = request.GET.get('specialite', '')
    if specialty_id.isdigit():
        selected_specialty = Specialty.objects.filter(pk=specialty_id).first()
        if selected_specialty:
            doctors = doctors.filter(specialties=selected_specialty)

    # Recherche texte ; distinct() car la jointure sur la relation
    # many-to-many renverrait un médecin une fois par spécialité.
    query = request.GET.get('q', '').strip()
    if query:
        doctors = doctors.filter(
            Q(first_name__icontains=query)
            | Q(last_name__icontains=query)
            | Q(specialties__name__icontains=query)
        ).distinct()

    page = Paginator(doctors, DOCTORS_PER_PAGE).get_page(request.GET.get('page'))

    # Paramètres à conserver dans les liens de pagination
    params = request.GET.copy()
    params.pop('page', None)

    return render(request, 'doctors/doctor_list.html', {
        'page': page,
        'specialties': specialties,
        'selected_specialty': selected_specialty,
        'query': query,
        'querystring': params.urlencode(),
    })


def doctor_detail(request, pk):
    """Profil public d'un médecin (404 s'il n'existe pas ou est désactivé)."""
    doctor = get_object_or_404(active_doctors(), pk=pk)

    # Confrères partageant au moins une spécialité
    colleagues = (
        active_doctors()
        .filter(specialties__in=doctor.specialties.all())
        .exclude(pk=doctor.pk)
        .distinct()[:3]
    )

    return render(request, 'doctors/doctor_detail.html', {
        'doctor': doctor,
        'colleagues': colleagues,
    })


# ---------------------------------------------------------------------
# Authentification
# ---------------------------------------------------------------------

class UserLoginView(LoginView):
    """
    Vue de connexion fournie par Django (vérifie le mot de passe,
    ouvre la session, protège contre le CSRF). On change seulement le
    template et le formulaire ; un utilisateur déjà connecté est renvoyé
    directement vers son espace.
    """
    template_name = 'accounts/login.html'
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    """Inscription publique : seuls les PATIENTS peuvent créer un compte
    (les médecins sont créés par l'administrateur dans l'admin)."""
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        form = PatientSignUpForm(request.POST)
        if form.is_valid():
            patient = form.save()          # mot de passe chiffré par UserCreationForm
            login(request, patient)        # connexion automatique après inscription
            messages.success(request, f"Bienvenue {patient.first_name} ! Votre compte patient a été créé.")
            return redirect('patient_dashboard')
    else:
        form = PatientSignUpForm()

    return render(request, 'accounts/register.html', {'form': form})


@login_required
def dashboard(request):
    """
    Point d'entrée après la connexion (LOGIN_REDIRECT_URL) :
    redirige chaque utilisateur vers l'espace correspondant à son rôle.
    """
    user = request.user
    if is_admin(user):
        return redirect('admin:index')
    if is_doctor(user):
        return redirect('doctor_dashboard')
    if is_patient(user):
        return redirect('patient_dashboard')

    messages.warning(request, "Votre compte n'est associé à aucun profil médecin ou patient.")
    return redirect('home')


@patient_required
def patient_dashboard(request):
    patient = request.user.patient
    upcoming = (
        Appointment.objects
        .filter(patient=patient, appointment_date__gte=timezone.now())
        .exclude(status=Appointment.Status.CANCELLED)
        .select_related('doctor')
    )
    return render(request, 'accounts/patient_dashboard.html', {
        'patient': patient,
        'upcoming': upcoming,
    })


@doctor_required
def doctor_dashboard(request):
    """Tableau de bord du médecin : compteurs, planning du jour et
    demandes en attente de confirmation."""
    doctor = request.user.doctor
    now = timezone.now()
    mine = Appointment.objects.filter(doctor=doctor).select_related('patient')
    active = mine.exclude(status=Appointment.Status.CANCELLED)

    today = active.filter(appointment_date__date=timezone.localdate()).order_by('appointment_date')
    pending = mine.filter(status=Appointment.Status.PENDING, appointment_date__gte=now).order_by('appointment_date')

    return render(request, 'accounts/doctor_dashboard.html', {
        'doctor': doctor,
        'today': today,
        'pending': pending[:5],
        'stats': {
            'today': today.count(),
            'pending': pending.count(),
            'upcoming': active.filter(appointment_date__gte=now).count(),
            'to_prescribe': mine.filter(
                status=Appointment.Status.CONFIRMED, appointment_date__lt=now, prescription='',
            ).count(),
        },
    })
