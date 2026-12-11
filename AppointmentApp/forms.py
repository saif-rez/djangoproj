from datetime import datetime, timedelta

from django import forms
from django.utils import timezone

from AccountApp.models import Doctor

from .models import Appointment
from .rules import MAX_DAYS_AHEAD, SLOT_MINUTES, slot_problem


class DoctorChoiceField(forms.ModelChoiceField):
    """Affiche « Dr Prénom Nom — Spécialités » dans la liste déroulante."""

    def label_from_instance(self, doctor):
        specialties = ", ".join(s.name for s in doctor.specialties.all())
        label = f"Dr {doctor.first_name} {doctor.last_name}"
        return f"{label} — {specialties}" if specialties else label


class AppointmentForm(forms.ModelForm):
    """
    Prise de rendez-vous par un patient.

    Le patient choisit le médecin, le jour, un créneau libre et le motif.
    appointment_date est calculée à partir du jour + de l'heure ; le
    patient connecté est fixé par la vue (jamais par le formulaire, sinon
    on pourrait réserver au nom d'un autre patient).
    """

    doctor = DoctorChoiceField(
        label="Médecin",
        queryset=Doctor.objects.filter(is_active=True)
        .prefetch_related('specialties').order_by('last_name', 'first_name'),
        empty_label="— Choisir un médecin —",
    )
    day = forms.DateField(
        label="Jour",
        widget=forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
    )
    slot = forms.TimeField(
        label="Créneau",
        required=True,
        error_messages={'required': "Choisissez un créneau horaire."},
        widget=forms.HiddenInput,  # rendu en boutons radio dans le template
    )

    class Meta:
        model = Appointment
        fields = ('doctor', 'reason')
        labels = {'reason': "Motif de la consultation"}
        widgets = {
            'reason': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': "Ex. : douleurs thoraciques depuis une semaine, contrôle annuel…",
            }),
        }

    def __init__(self, *args, patient=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.patient = patient
        today = timezone.localdate()
        self.fields['day'].widget.attrs.update({
            'min': today.isoformat(),
            'max': (today + timedelta(days=MAX_DAYS_AHEAD)).isoformat(),
        })

    def clean_reason(self):
        reason = self.cleaned_data['reason'].strip()
        if len(reason) < 5:
            raise forms.ValidationError("Décrivez brièvement le motif (5 caractères minimum).")
        return reason

    def clean(self):
        cleaned = super().clean()
        doctor, day, slot = cleaned.get('doctor'), cleaned.get('day'), cleaned.get('slot')
        if not (doctor and day and slot):
            return cleaned

        start = timezone.make_aware(datetime.combine(day, slot), timezone.get_current_timezone())
        problem = slot_problem(doctor, self.patient, start)
        if problem:
            self.add_error('slot', problem)
            return cleaned

        # Renseigne l'instance AVANT la validation du modèle (_post_clean),
        # pour que Appointment.clean() (date future) s'applique aussi.
        self.instance.patient = self.patient
        self.instance.appointment_date = start
        self.instance.duration_minutes = SLOT_MINUTES
        self.instance.status = Appointment.Status.PENDING
        return cleaned
