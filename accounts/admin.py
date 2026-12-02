from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Consent, LoginAttempt, User, UserToken


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ('-date_joined',)
    list_display = ('email', 'full_name', 'phone', 'role', 'status', 'is_staff', 'date_joined')
    list_filter = ('role', 'status', 'is_staff')
    search_fields = ('email', 'full_name', 'phone')
    readonly_fields = ('last_login', 'date_joined', 'email_verified_at', 'deleted_at')
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        ('ข้อมูลส่วนตัว', {'fields': ('full_name', 'phone', 'backup_phone', 'province', 'profile_image')}),
        ('บัญชี', {'fields': ('role', 'status', 'email_verified_at', 'deleted_at')}),
        ('สิทธิ์ Admin', {'fields': ('is_active', 'is_staff', 'is_superuser', 'groups', 'user_permissions')}),
        ('เวลา', {'fields': ('last_login', 'date_joined')}),
    )
    add_fieldsets = ((None, {'classes': ('wide',),
                             'fields': ('email', 'full_name', 'role', 'status', 'password1', 'password2')}),)


@admin.register(LoginAttempt)
class LoginAttemptAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'ip_address', 'identifier', 'action', 'success')
    list_filter = ('action', 'success')
    search_fields = ('ip_address', 'identifier')


@admin.register(Consent)
class ConsentAdmin(admin.ModelAdmin):
    list_display = ('user', 'consent_type', 'policy_version', 'accepted_at', 'withdrawn_at')
    list_filter = ('consent_type', 'policy_version')


@admin.register(UserToken)
class UserTokenAdmin(admin.ModelAdmin):
    list_display = ('user', 'type', 'expires_at', 'used_at')
    list_filter = ('type',)
    readonly_fields = ('token_hash',)
