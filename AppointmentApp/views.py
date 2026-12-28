from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from AccountApp.models import Doctor
from AccountApp.roles import is_doctor, is_patient, patient_required

from .forms import AppointmentForm
from .models import Appointment
from .rules import CANCELLATION_DELAY, available_slots, can_patient_cancel


def _own_appointment(request, pk):
    """Rendez-vous du patient connecté, sinon 404 : un patient ne peut
    ni voir ni deviner l'existence des rendez-vous des autres."""
    return get_object_or_404(
        Appointment.objects.select_related('doctor'),
        pk=pk, patient=request.user.patient,
    )


@patient_required
def appointment_list(request):
    """Mes rendez-vous : à venir (les plus proches d'abord) et historique."""
    now = timezone.now()
    mine = (
        Appointment.objects
        .filter(patient=request.user.patient)
        .select_related('doctor')
        .prefetch_related('doctor__specialties')
    )
    upcoming = list(mine.filter(appointment_date__gte=now).order_by('appointment_date'))
    past = mine.filter(appointment_date__lt=now).order_by('-appointment_date')
    for appointment in upcoming:
        appointment.can_cancel = can_patient_cancel(appointment)

    return render(request, 'appointments/appointment_list.html', {
        'upcoming': upcoming,
        'past': past,
        'cancellation_hours': int(CANCELLATION_DELAY.total_seconds() // 3600),
    })


@patient_required
def appointment_create(request):
    """
    Prise de rendez-vous en deux temps, sans JavaScript obligatoire :
      1. GET  ?doctor=..&day=..  → affiche les créneaux libres ;
      2. POST                    → vérifie de nouveau le créneau et enregistre.
    """
    patient = request.user.patient

    if request.method == 'POST':
        form = AppointmentForm(request.POST, patient=patient)
        if form.is_valid():
            try:
                # La UniqueConstraint (doctor, appointment_date) reste le
                # dernier rempart si deux patients valident en même temps.
                with transaction.atomic():
                    appointment = form.save()
            except IntegrityError:
                form.add_error('slot', "Ce créneau vient d'être réservé. Veuillez en choisir un autre.")
            else:
                messages.success(
                    request,
                    "Votre demande de rendez-vous a été enregistrée. "
                    "Elle est en attente de confirmation par le médecin.",
                )
                return redirect('appointment_detail', pk=appointment.pk)
    else:
        # Pré-remplissage depuis l'URL (ex. bouton du profil d'un médecin)
        initial = {}
        doctor_id = request.GET.get('doctor') or request.GET.get('medecin')
        if doctor_id and doctor_id.isdigit():
            initial['doctor'] = doctor_id
        if request.GET.get('day'):
            initial['day'] = request.GET['day']
        form = AppointmentForm(initial=initial, patient=patient)

    # Créneaux libres pour le médecin et le jour choisis
    doctor = _selected_doctor(form)
    day = _selected_day(form)
    slots = available_slots(doctor, day, patient=patient) if doctor and day else []

    selected_slot = form.data.get('slot', '') if form.is_bound else ''
    return render(request, 'appointments/appointment_form.html', {
        'form': form,
        'doctor': doctor,
        'day': day,
        'slots': slots,
        'selected_slot': selected_slot,
    })


def _selected_doctor(form):
    value = form.data.get('doctor') if form.is_bound else form.initial.get('doctor')
    if value and str(value).isdigit():
        return Doctor.objects.filter(pk=value, is_active=True).prefetch_related('specialties').first()
    return None


def _selected_day(form):
    value = form.data.get('day') if form.is_bound else form.initial.get('day')
    try:
        day = date.fromisoformat(str(value)) if value else None
    except ValueError:
        return None
    if day and day < timezone.localdate():
        return None
    return day


@patient_required
def appointment_detail(request, pk):
    appointment = _own_appointment(request, pk)
    return render(request, 'appointments/appointment_detail.html', {
        'appointment': appointment,
        'can_cancel': can_patient_cancel(appointment),
        'cancellation_hours': int(CANCELLATION_DELAY.total_seconds() // 3600),
        'now': timezone.now(),
    })


@patient_required
@require_http_methods(['GET', 'POST'])
def appointment_cancel(request, pk):
    """GET : page de confirmation. POST : annulation (le RDV n'est pas
    supprimé, son statut passe à CANCELLED pour garder l'historique)."""
    appointment = _own_appointment(request, pk)

    if not can_patient_cancel(appointment):
        messages.error(request, "Ce rendez-vous ne peut plus être annulé en ligne. Contactez le cabinet.")
        return redirect('appointment_detail', pk=appointment.pk)

    if request.method == 'POST':
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=['status', 'updated_at'])
        messages.success(request, "Votre rendez-vous a été annulé.")
        return redirect('appointment_list')

    return render(request, 'appointments/appointment_cancel.html', {'appointment': appointment})


@login_required
def appointment_prescription(request, pk):
    """Téléchargement de l'ordonnance, réservé au patient ET au médecin du
    rendez-vous (les fichiers médicaux ne sont pas publics dans /media/).
    Tout autre utilisateur reçoit une 404, comme si le RDV n'existait pas."""
    user = request.user
    owner = Q(pk__in=[])                       # aucun RDV par défaut
    if is_patient(user):
        owner |= Q(patient=user.patient)
    if is_doctor(user):
        owner |= Q(doctor=user.doctor)
    appointment = get_object_or_404(Appointment.objects.filter(owner), pk=pk)

    if not appointment.prescription:
        raise Http404("Aucune ordonnance pour ce rendez-vous.")
    return FileResponse(
        appointment.prescription.open('rb'),
        as_attachment=True,
        filename=f"ordonnance_{appointment.pk}.pdf",
    )
