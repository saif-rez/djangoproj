"""
Context processor : rend is_patient / is_doctor disponibles dans TOUS
les templates (déclaré dans settings.TEMPLATES), par exemple pour
n'afficher « Prendre rendez-vous » qu'aux visiteurs et aux patients.
"""

from .roles import is_doctor, is_patient


def user_roles(request):
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'is_patient': False, 'is_doctor': False}
    return {'is_patient': is_patient(user), 'is_doctor': is_doctor(user)}
