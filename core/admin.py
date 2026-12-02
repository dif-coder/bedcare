from django.contrib import admin

from .models import Attachment, AuditLog, Notification


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """audit_logs อ่านได้อย่างเดียว ห้ามแก้หรือลบ"""

    list_display = ('created_at', 'user', 'action', 'table_name', 'record_id', 'patient', 'ip_address')
    list_filter = ('action', 'table_name')
    search_fields = ('user__email', 'table_name')

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'user', 'type', 'severity', 'message', 'read_at')
    list_filter = ('severity', 'type')


@admin.register(Attachment)
class AttachmentAdmin(admin.ModelAdmin):
    list_display = ('patient', 'owner_type', 'owner_id', 'category', 'original_name', 'size_bytes')
