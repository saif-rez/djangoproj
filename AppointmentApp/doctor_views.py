"""
Espace médecin : ses rendez-vous, confirmation / annulation, infos patient
et dépôt de l'ordonnance PDF.

Toutes les vues sont protégées par @doctor_required (AccountApp/roles.py)
et ne travaillent que sur les rendez-vous DU médecin connecté.
"""

import uuid

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from AccountApp.roles import doctor_required

from .forms import PrescriptionForm
from .models import Appointment
from .rules import can_doctor_cancel, can_doctor_confirm, can_upload_prescription

PER_PAGE = 15

# Filtres de période de la liste : valeur dans l'URL → libellé
PERIODS = {
    'a-venir': "À venir",
    'aujourdhui': "Aujourd'hui",
    'passes': "Passés",
    'tous': "Tous",
}


def _doctor_appointment(request, pk):
    """RDV du médecin connecté, sinon 404 (un médecin ne voit pas les
    rendez-vous de ses confrères)."""
    return get_object_or_404(
        Appointment.objects.select_related('patient'),
        pk=pk, doctor=request.user.doctor,
    )


@doctor_required
def doctor_appointment_list(request):
    """Liste des RDV du médecin, filtrable par période et par statut (GET)."""
    now = timezone.now()
    appointments = Appointment.objects.filter(doctor=request.user.doctor).select_related('patient')

    period = request.GET.get('periode', 'a-venir')
    if period not in PERIODS:
        period = 'a-venir'
    if period == 'a-venir':
        appointments = appointments.filter(appointment_date__gte=now).order_by('appointment_date')
    elif period == 'aujourdhui':
        appointments = appointments.filter(appointment_date__date=timezone.localdate()).order_by('appointment_date')
    elif period == 'passes':
        appointments = appointments.filter(appointment_date__lt=now).order_by('-appointment_date')
    else:
        appointments = appointments.order_by('-appointment_date')

    status = request.GET.get('statut', '')
    if status in Appointment.Status.values:
        appointments = appointments.filter(status=status)
    else:
        status = ''

    page = Paginator(appointments, PER_PAGE).get_page(request.GET.get('page'))
    for appointment in page:
        appointment.can_confirm = can_doctor_confirm(appointment)

    params = request.GET.copy()
    params.pop('page', None)
    return render(request, 'appointments/doctor/appointment_list.html', {
        'page': page,
        'periods': PERIODS,
        'period': period,
        'statuses': Appointment.Status.choices,
        'status': status,
        'querystring': params.urlencode(),
    })


@doctor_required
def doctor_appointment_detail(request, pk):
    """
    Détail d'un RDV : informations du patient, historique du patient
    avec ce médecin, actions (confirmer / annuler) et dépôt de l'ordonnance.
    POST = dépôt (ou remplacement) de l'ordonnance PDF.
    """
    appointment = _doctor_appointment(request, pk)
    upload_allowed = can_upload_prescription(appointment)

    if request.method == 'POST':
        if not upload_allowed:
            messages.error(request, "L'ordonnance se dépose après une consultation confirmée.")
            return redirect('doctor_appointment_detail', pk=appointment.pk)

        old_file = appointment.prescription.name if appointment.prescription else None
        form = PrescriptionForm(request.POST, request.FILES, instance=appointment)
        if form.is_valid():
            # Nom de fichier neutre et imprévisible (le nom d'origine peut
            # contenir des données personnelles) ; upload_to='prescriptions/'
            # du modèle est conservé.
            form.instance.prescription.name = f"ordonnance_{appointment.pk}_{uuid.uuid4().hex[:12]}.pdf"
            form.save()
            if old_file:
                appointment.prescription.storage.delete(old_file)   # pas de fichier orphelin
            messages.success(request, "L'ordonnance a été enregistrée. Le patient peut la télécharger.")
            return redirect('doctor_appointment_detail', pk=appointment.pk)
    else:
        form = PrescriptionForm(instance=appointment)

    patient = appointment.patient
    history = (
        Appointment.objects
        .filter(doctor=request.user.doctor, patient=patient)
        .exclude(pk=appointment.pk)
        .order_by('-appointment_date')[:10]
    )
    today = timezone.localdate()
    age = today.year - patient.birth_date.year - (
        (today.month, today.day) < (patient.birth_date.month, patient.birth_date.day)
    )

    return render(request, 'appointments/doctor/appointment_detail.html', {
        'appointment': appointment,
        'patient': patient,
        'age': age,
        'history': history,
        'form': form,
        'can_confirm': can_doctor_confirm(appointment),
        'can_cancel': can_doctor_cancel(appointment),
        'upload_allowed': upload_allowed,
    })


@doctor_required
@require_POST
def doctor_appointment_confirm(request, pk):
    """PENDING → CONFIRMED (POST uniquement : jeton CSRF obligatoire)."""
    appointment = _doctor_appointment(request, pk)
    if can_doctor_confirm(appointment):
        appointment.status = Appointment.Status.CONFIRMED
        appointment.save(update_fields=['status', 'updated_at'])
        messages.success(request, "Le rendez-vous est confirmé.")
    else:
        messages.error(request, "Ce rendez-vous ne peut pas être confirmé.")
    # Retour à la page d'origine (liste ou détail), seulement si c'est une
    # URL de notre site : évite une redirection ouverte vers un site tiers.
    next_url = request.POST.get('next', '')
    if url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        return redirect(next_url)
    return redirect('doctor_appointment_detail', pk=appointment.pk)


@doctor_required
def doctor_appointment_cancel(request, pk):
    """GET : page de confirmation. POST : statut CANCELLED (le RDV est
    conservé pour l'historique, il n'est pas supprimé)."""
    appointment = _doctor_appointment(request, pk)
    if not can_doctor_cancel(appointment):
        messages.error(request, "Ce rendez-vous ne peut plus être annulé.")
        return redirect('doctor_appointment_detail', pk=appointment.pk)

    if request.method == 'POST':
        appointment.status = Appointment.Status.CANCELLED
        appointment.save(update_fields=['status', 'updated_at'])
        messages.success(request, "Le rendez-vous a été annulé.")
        return redirect('doctor_appointment_detail', pk=appointment.pk)

    return render(request, 'appointments/doctor/appointment_cancel.html', {'appointment': appointment})
