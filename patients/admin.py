from django.contrib import admin

from .models import (EmergencyContact, Invitation, Patient, PatientAllergy, PatientCaregiver, PatientCondition,
                     PatientEquipment, PatientProfessionalAccess)


class CaregiverInline(admin.TabularInline):
    model = PatientCaregiver
    fk_name = 'patient'
    extra = 0
    raw_id_fields = ('user', 'invited_by')


class ContactInline(admin.TabularInline):
    model = EmergencyContact
    extra = 0


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ('id', 'full_name', 'gender', 'birth_date', 'status', 'created_by', 'created_at')
    list_filter = ('status', 'gender')
    search_fields = ('full_name', 'hn')
    inlines = [CaregiverInline, ContactInline]
    raw_id_fields = ('created_by',)


@admin.register(Invitation)
class InvitationAdmin(admin.ModelAdmin):
    list_display = ('patient', 'invite_type', 'invitee_email', 'caregiver_role', 'expires_at', 'accepted_at',
                    'cancelled_at')
    readonly_fields = ('token_hash',)


@admin.register(PatientProfessionalAccess)
class AccessAdmin(admin.ModelAdmin):
    list_display = ('patient', 'professional', 'status', 'expires_at')
    list_filter = ('status',)


for m in (PatientCondition, PatientAllergy, PatientEquipment, PatientCaregiver, EmergencyContact):
    admin.site.register(m)
