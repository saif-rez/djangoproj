"""
Règles métier des rendez-vous (prise, conflits, annulation).

Elles sont regroupées ici (et non dans les vues) pour être réutilisées
par le formulaire, les vues, les tests et plus tard l'API REST.
Le modèle Appointment n'est pas modifié : aucune migration nécessaire.
"""

from datetime import datetime, time, timedelta

from django.utils import timezone

from .models import Appointment

# ----- Paramètres du cabinet (modifiables ici) -----
OPENING_TIME = time(8, 0)         # premier créneau
CLOSING_TIME = time(18, 0)        # fin de journée (le dernier RDV doit finir avant)
SLOT_MINUTES = 30                 # durée d'un créneau = duration_minutes par défaut
WORKING_DAYS = {0, 1, 2, 3, 4, 5}  # lundi (0) → samedi (5) ; fermé le dimanche
MAX_DAYS_AHEAD = 90               # réservation au plus 3 mois à l'avance
CANCELLATION_DELAY = timedelta(hours=24)  # annulation patient jusqu'à 24 h avant

# Statuts qui occupent réellement un créneau (un RDV annulé le libère)
ACTIVE_STATUSES = (Appointment.Status.PENDING, Appointment.Status.CONFIRMED)


def end_of(appointment):
    return appointment.appointment_date + timedelta(minutes=appointment.duration_minutes)


def overlaps(start, end, appointment):
    """Deux intervalles [début, fin[ se chevauchent si chacun commence
    avant la fin de l'autre."""
    return appointment.appointment_date < end and end_of(appointment) > start


def day_slots(day):
    """Heures de début de tous les créneaux d'une journée (datetimes
    « aware » dans le fuseau du cabinet, TIME_ZONE)."""
    if day.weekday() not in WORKING_DAYS:
        return []
    tz = timezone.get_current_timezone()
    current = timezone.make_aware(datetime.combine(day, OPENING_TIME), tz)
    closing = timezone.make_aware(datetime.combine(day, CLOSING_TIME), tz)
    slots = []
    while current + timedelta(minutes=SLOT_MINUTES) <= closing:
        slots.append(current)
        current += timedelta(minutes=SLOT_MINUTES)
    return slots


def _appointments_of_day(day, **filters):
    return list(Appointment.objects.filter(appointment_date__date=day, **filters))


def slot_problem(doctor, patient, start, duration=SLOT_MINUTES, exclude_pk=None):
    """
    Vérifie un créneau. Renvoie None s'il est libre, sinon le message
    d'erreur à afficher. Règles :
      1. dans le futur, et au plus MAX_DAYS_AHEAD jours à l'avance ;
      2. jour ouvré, entre OPENING_TIME et CLOSING_TIME ;
      3. le médecin n'a pas déjà un RDV actif qui chevauche ;
      4. le patient n'a pas déjà un RDV actif qui chevauche (même avec un autre médecin) ;
      5. aucun RDV (même annulé) du médecin exactement à cette heure :
         c'est la UniqueConstraint (doctor, appointment_date) de l'énoncé.
    """
    now = timezone.now()
    end = start + timedelta(minutes=duration)
    local_start = timezone.localtime(start)

    if start <= now:
        return "Ce créneau est déjà passé."
    if local_start.date() > timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD):
        return f"Les rendez-vous se prennent au plus {MAX_DAYS_AHEAD} jours à l'avance."
    if start not in day_slots(local_start.date()):
        return "Ce créneau est en dehors des horaires du cabinet."

    day = local_start.date()
    doctor_day = [a for a in _appointments_of_day(day, doctor=doctor) if a.pk != exclude_pk]

    if any(a.status in ACTIVE_STATUSES and overlaps(start, end, a) for a in doctor_day):
        return "Ce créneau vient d'être réservé. Veuillez en choisir un autre."
    if any(a.appointment_date == start for a in doctor_day):
        return "Ce créneau n'est plus disponible. Veuillez en choisir un autre."

    if patient is not None:
        patient_day = _appointments_of_day(day, patient=patient, status__in=ACTIVE_STATUSES)
        if any(a.pk != exclude_pk and overlaps(start, end, a) for a in patient_day):
            return "Vous avez déjà un rendez-vous sur ce créneau."
    return None


def available_slots(doctor, day, patient=None):
    """Créneaux libres d'un médecin pour une journée (même règles que
    slot_problem, mais en 2 requêtes pour toute la journée)."""
    now = timezone.now()
    if day > timezone.localdate() + timedelta(days=MAX_DAYS_AHEAD):
        return []

    doctor_day = _appointments_of_day(day, doctor=doctor)
    patient_day = (
        _appointments_of_day(day, patient=patient, status__in=ACTIVE_STATUSES) if patient else []
    )
    taken_exact = {a.appointment_date for a in doctor_day}
    active = [a for a in doctor_day if a.status in ACTIVE_STATUSES] + patient_day

    free = []
    for start in day_slots(day):
        end = start + timedelta(minutes=SLOT_MINUTES)
        if start <= now or start in taken_exact:
            continue
        if any(overlaps(start, end, a) for a in active):
            continue
        free.append(start)
    return free


def can_patient_cancel(appointment):
    """Un patient peut annuler un RDV en attente ou confirmé, au plus
    tard CANCELLATION_DELAY avant l'heure du rendez-vous."""
    return (
        appointment.status in ACTIVE_STATUSES
        and appointment.appointment_date - timezone.now() >= CANCELLATION_DELAY
    )


# ---------------------------------------------------------------------
# Règles côté médecin (étape 5)
# ---------------------------------------------------------------------

PRESCRIPTION_MAX_SIZE = 5 * 1024 * 1024   # 5 Mo


def can_doctor_confirm(appointment):
    """Seul un RDV « En attente » peut être confirmé. Un RDV passé reste
    confirmable (l'énoncé exige qu'un RDV passé reste modifiable)."""
    return appointment.status == Appointment.Status.PENDING


def can_doctor_cancel(appointment):
    """Le médecin peut annuler un RDV en attente ou confirmé tant qu'il
    n'a pas eu lieu (pas de délai de 24 h, contrairement au patient)."""
    return appointment.status in ACTIVE_STATUSES and appointment.appointment_date > timezone.now()


def can_upload_prescription(appointment):
    """L'ordonnance est déposée APRÈS la consultation (énoncé) : le RDV
    doit être confirmé et son heure de début atteinte."""
    return (
        appointment.status == Appointment.Status.CONFIRMED
        and appointment.appointment_date <= timezone.now()
    )
