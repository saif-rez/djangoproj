from django.urls import path

from . import doctor_views

# Inclus sous le préfixe « espace-medecin/rendez-vous/ » (GestionCabinetMedical/urls.py)
urlpatterns = [
    path('', doctor_views.doctor_appointment_list, name='doctor_appointment_list'),
    path('<int:pk>/', doctor_views.doctor_appointment_detail, name='doctor_appointment_detail'),
    path('<int:pk>/confirmer/', doctor_views.doctor_appointment_confirm, name='doctor_appointment_confirm'),
    path('<int:pk>/annuler/', doctor_views.doctor_appointment_cancel, name='doctor_appointment_cancel'),
]
