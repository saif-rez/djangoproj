
from django.contrib import admin
from .models import Appointment


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):

    list_display = (
        'id',
        'doctor',
        'patient',
        'appointment_date',
        'duration_minutes',
        'status',
        'created_at'
    )

    list_filter = (
        'status',
        'appointment_date',
        'created_at'
    )

    search_fields = (
        'doctor__username',
        'patient__username',
        'reason'
    )

    date_hierarchy = 'appointment_date'

    ordering = ('appointment_date',)

    list_select_related = ('doctor', 'patient')
