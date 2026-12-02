from django.contrib import admin, messages
from django.core.mail import send_mail
from django.utils import timezone

from .models import ProfessionalProfile, RecommendationTemplate


def _review(modeladmin, request, queryset, status, text):
    now = timezone.now()
    count = 0
    for p in queryset.select_related('user'):
        p.verify_status, p.reviewed_by, p.reviewed_at = status, request.user, now
        p.save(update_fields=['verify_status', 'reviewed_by', 'reviewed_at', 'updated_at'])
        send_mail(f'ผลการตรวจสอบบัญชีแพทย์ BedCare: {text}',
                  f'สวัสดีคุณ{p.user.full_name}\n\nบัญชีของคุณ{text}\n{p.review_note}\n\nBedCare',
                  None, [p.user.email], fail_silently=True)
        count += 1
    messages.success(request, f'{text} {count} บัญชี')


@admin.action(description='อนุมัติบัญชีที่เลือก')
def approve(modeladmin, request, queryset):
    _review(modeladmin, request, queryset, 'approved', 'ได้รับการอนุมัติแล้ว')


@admin.action(description='ปฏิเสธบัญชีที่เลือก (กรอกเหตุผลใน review_note ก่อน)')
def reject(modeladmin, request, queryset):
    _review(modeladmin, request, queryset, 'rejected', 'ไม่ผ่านการตรวจสอบ')


@admin.register(ProfessionalProfile)
class ProfessionalProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'profession', 'license_no', 'workplace', 'verify_status', 'reviewed_at')
    list_filter = ('verify_status', 'profession')
    search_fields = ('user__full_name', 'user__email', 'license_no')
    readonly_fields = ('reviewed_by', 'reviewed_at')
    actions = [approve, reject]


admin.site.register(RecommendationTemplate)
