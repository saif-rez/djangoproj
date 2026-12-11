"""
Rôles des utilisateurs et protection des pages privées.

Doctor et Patient héritent de User (héritage multi-tables) : Django crée
automatiquement un lien inverse « un-à-un » de User vers chaque enfant.
On peut donc écrire user.doctor ou user.patient ; si la ligne n'existe
pas, Django lève une exception qui hérite d'AttributeError, d'où
l'utilisation de hasattr().
"""

from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def is_doctor(user):
    return user.is_authenticated and hasattr(user, 'doctor')


def is_patient(user):
    return user.is_authenticated and hasattr(user, 'patient')


def is_admin(user):
    return user.is_authenticated and user.is_staff


def role_required(check):
    """
    Décorateur de vue :
    - visiteur non connecté  -> redirigé vers la page de connexion
      (avec ?next=... pour revenir ensuite sur la page demandée) ;
    - connecté mais mauvais rôle -> erreur 403 (accès interdit).
    """
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if not check(request.user):
                raise PermissionDenied("Vous n'avez pas accès à cette page.")
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator


patient_required = role_required(is_patient)
doctor_required = role_required(is_doctor)
