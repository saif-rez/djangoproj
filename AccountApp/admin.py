
from django.contrib import admin
from .models import User, Doctor, Patient, Specialty


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ('username', 'first_name', 'last_name', 'email', 'is_staff')
    search_fields = ('username', 'first_name', 'last_name', 'email')
    list_filter = ('is_staff', 'is_active')


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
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

    filter_horizontal = ('specialties',)

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('license_number',)
        return ()


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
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

    list_filter = ('birth_date',)

    def get_readonly_fields(self, request, obj=None):
        if obj:
            return ('national_id',)
        return ()


@admin.register(Specialty)
class SpecialtyAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')
    search_fields = ('name',)
