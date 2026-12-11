from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home, name='home'),

    # Médecins et spécialités (pages publiques)
    path('specialites/', views.specialty_list, name='specialty_list'),
    path('medecins/', views.doctor_list, name='doctor_list'),
    path('medecins/<int:pk>/', views.doctor_detail, name='doctor_detail'),

    # Authentification
    path('connexion/', views.UserLoginView.as_view(), name='login'),
    # LogoutView n'accepte que POST (protection CSRF) : voir le formulaire dans base.html
    path('deconnexion/', LogoutView.as_view(), name='logout'),
    path('inscription/', views.register, name='register'),

    # Redirection selon le rôle, puis espaces privés
    path('mon-espace/', views.dashboard, name='dashboard'),
    path('espace-patient/', views.patient_dashboard, name='patient_dashboard'),
    path('espace-medecin/', views.doctor_dashboard, name='doctor_dashboard'),
]
