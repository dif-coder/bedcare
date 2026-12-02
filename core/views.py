import mimetypes

from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .models import Attachment, Notification
from .permissions import FILES, get_patient_or_404, patients_for


def home(request):
    user = request.user
    if not user.is_authenticated:
        return render(request, 'core/landing.html')
    if user.is_professional:
        return render(request, 'core/professional_home.html')
    patients = list(patients_for(user))
    if not patients:
        return render(request, 'core/onboarding.html')
    if len(patients) == 1:
        return redirect('carelogs:dashboard', patient_id=patients[0].id)
    return redirect('patients:list')


@login_required
def download_attachment(request, attachment_id):
    """ส่งไฟล์แนบหลังตรวจสิทธิ์ — media/ ไม่เปิดเป็น URL สาธารณะ"""
    att = get_object_or_404(Attachment, pk=attachment_id, deleted_at__isnull=True)
    get_patient_or_404(request.user, att.patient_id, FILES, request)
    return protected_file_response(att.file, att.original_name, att.mime_type)


def protected_file_response(field_file, filename=None, mime_type=None):
    if not field_file:
        raise Http404
    try:
        fh = field_file.open('rb')
    except FileNotFoundError:
        raise Http404
    mime = mime_type or mimetypes.guess_type(field_file.name)[0] or 'application/octet-stream'
    resp = FileResponse(fh, content_type=mime, filename=filename or field_file.name.rsplit('/', 1)[-1])
    resp['Cache-Control'] = 'private, max-age=0'
    resp['X-Content-Type-Options'] = 'nosniff'
    return resp


@login_required
def notifications(request):
    items = request.user.notifications.select_related('patient')[:100]
    return render(request, 'core/notifications.html', {'items': items})


@login_required
def notification_open(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    if n.read_at is None:
        n.read_at = timezone.now()
        n.save(update_fields=['read_at', 'updated_at'])
    if n.link_url and url_has_allowed_host_and_scheme(n.link_url, allowed_hosts={request.get_host()}):
        return redirect(n.link_url)
    return redirect('core:notifications')


@login_required
@require_POST
def notifications_read_all(request):
    request.user.notifications.filter(read_at__isnull=True).update(read_at=timezone.now())
    return redirect('core:notifications')
