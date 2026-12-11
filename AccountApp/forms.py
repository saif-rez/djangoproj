from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.utils import timezone

from .models import Patient


class LoginForm(AuthenticationForm):
    """Formulaire de connexion de Django, avec des libellés en français."""

    username = forms.CharField(
        label="Nom d'utilisateur",
        widget=forms.TextInput(attrs={'autofocus': True, 'autocomplete': 'username'}),
    )
    password = forms.CharField(
        label="Mot de passe",
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}),
    )


class PatientSignUpForm(UserCreationForm):
    """
    Inscription d'un patient.

    UserCreationForm gère les deux champs de mot de passe, leur
    vérification (AUTH_PASSWORD_VALIDATORS) et le chiffrement
    (set_password). Meta.model = Patient : le save() crée donc à la fois
    la ligne User et la ligne Patient (héritage multi-tables).

    Les validators du modèle (national_id et phone sur 8 chiffres,
    birth_date dans le passé, national_id unique) sont exécutés
    automatiquement par le ModelForm.
    """

    class Meta(UserCreationForm.Meta):
        model = Patient
        fields = (
            'username', 'first_name', 'last_name', 'email',
            'national_id', 'phone', 'birth_date',
        )
        labels = {
            'username': "Nom d'utilisateur",
            'first_name': "Prénom",
            'last_name': "Nom",
            'email': "Adresse e-mail",
            'national_id': "Numéro de CIN",
            'phone': "Téléphone",
            'birth_date': "Date de naissance",
        }
        help_texts = {
            'username': "Lettres, chiffres et @ . + - _ uniquement.",
            'national_id': "8 chiffres.",
            'phone': "8 chiffres.",
        }
        widgets = {
            'national_id': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8}),
            'phone': forms.TextInput(attrs={'inputmode': 'numeric', 'maxlength': 8, 'autocomplete': 'tel'}),
            'birth_date': forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d'),
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Champs obligatoires à l'inscription (facultatifs dans AbstractUser)
        for name in ('first_name', 'last_name', 'email'):
            self.fields[name].required = True
        # Le calendrier du navigateur ne propose pas de date future
        self.fields['birth_date'].widget.attrs['max'] = timezone.localdate().isoformat()
        self.fields['password1'].label = "Mot de passe"
        self.fields['password2'].label = "Confirmation du mot de passe"

    def clean_username(self):
        """
        L'unicité du nom d'utilisateur doit être vérifiée sur TOUS les
        utilisateurs (médecins, patients, admins), pas seulement sur la
        table Patient : on interroge donc get_user_model().
        """
        username = self.cleaned_data['username']
        if get_user_model().objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ce nom d'utilisateur est déjà utilisé.")
        return username
