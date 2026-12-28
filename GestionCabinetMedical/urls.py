
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    # Routes du Front Office (accueil, connexion, inscription, espaces)
    path('', include('AccountApp.urls')),
    # Rendez-vous des patients
    path('rendez-vous/', include('AppointmentApp.urls')),
    # Rendez-vous côté médecin (confirmer, annuler, ordonnance)
    path('espace-medecin/rendez-vous/', include('AppointmentApp.doctor_urls')),
    # Remarque : les ordonnances (MEDIA_ROOT) ne sont volontairement PAS
    # servies publiquement ; elles passent par une vue qui vérifie que
    # l'utilisateur est le patient ou le médecin du rendez-vous.
]
