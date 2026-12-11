
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import User, Doctor, Patient, Specialty


# Les admins de User, Doctor et Patient héritent de UserAdmin de Django :
# - le formulaire de création demande le mot de passe deux fois et le
#   CHIFFRE (set_password) au lieu de l'enregistrer en clair ;
# - le formulaire de modification affiche le hash en lecture seule avec un
#   lien « changer le mot de passe ».

@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'first_name', 'last_name', 'email', 'is_staff')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    list_filter = ('is_staff', 'is_active')


@admin.register(Doctor)
class DoctorAdmin(BaseUserAdmin):
    list_display = (
        'username',
        'first_name',
        'last_name',
        'license_number',
        'phone'
    )

    search_fields = (
        'username',
        'first_name',
        'last_name',
        'license_number'
    )

    list_filter = ('specialties', 'is_active')

    filter_horizontal = ('specialties',)

    # Formulaire de modification
    fieldsets = (
        ('Compte', {'fields': ('username', 'password')}),
        ('Identité', {'fields': ('first_name', 'last_name', 'email')}),
        ('Informations médecin', {'fields': ('license_number', 'phone', 'specialties')}),
        ('Statut', {'fields': ('is_active', 'last_login', 'date_joined')}),
    )

    # Formulaire de création
    add_fieldsets = (
        ('Compte', {
            'classes': ('wide',),
            'fields': ('username', 'usable_password', 'password1', 'password2'),
        }),
        ('Identité', {'fields': ('first_name', 'last_name', 'email')}),
        ('Informations médecin', {'fields': ('license_number', 'phone', 'specialties')}),
    )

    # license_number : identifiant métier non modifiable après création
    def get_readonly_fields(self, request, obj=None):
        readonly = ('last_login', 'date_joined')
        if obj:
            return readonly + ('license_number',)
        return readonly


@admin.register(Patient)
class PatientAdmin(BaseUserAdmin):
    list_display = (
        'username',
        'first_name',
        'last_name',
        'national_id',
        'phone',
        'birth_date'
    )

    search_fields = (
        'username',
        'first_name',
        'last_name',
        'national_id'
    )

    list_filter = ('birth_date', 'is_active')

    filter_horizontal = ()

    fieldsets = (
        ('Compte', {'fields': ('username', 'password')}),
        ('Identité', {'fields': ('first_name', 'last_name', 'email')}),
        ('Informations patient', {'fields': ('national_id', 'phone', 'birth_date')}),
        ('Statut', {'fields': ('is_active', 'last_login', 'date_joined')}),
    )

    add_fieldsets = (
        ('Compte', {
            'classes': ('wide',),
            'fields': ('username', 'usable_password', 'password1', 'password2'),
        }),
        ('Identité', {'fields': ('first_name', 'last_name', 'email')}),
        ('Informations patient', {'fields': ('national_id', 'phone', 'birth_date')}),
    )

    # national_id : identifiant métier non modifiable après création
    def get_readonly_fields(self, request, obj=None):
        readonly = ('last_login', 'date_joined')
        if obj:
            return readonly + ('national_id',)
        return readonly


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
