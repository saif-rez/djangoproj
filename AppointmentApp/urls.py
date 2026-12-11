from django.urls import path

from . import views

# Inclus sous le préfixe « rendez-vous/ » (voir GestionCabinetMedical/urls.py)
urlpatterns = [
    path('', views.appointment_list, name='appointment_list'),
    path('nouveau/', views.appointment_create, name='appointment_create'),
    path('<int:pk>/', views.appointment_detail, name='appointment_detail'),
    path('<int:pk>/annuler/', views.appointment_cancel, name='appointment_cancel'),
    path('<int:pk>/ordonnance/', views.appointment_prescription, name='appointment_prescription'),
]
