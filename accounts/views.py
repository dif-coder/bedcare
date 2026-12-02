from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse, reverse_lazy
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from core.utils import client_ip
from patients.models import PatientCaregiver

from .backends import EmailOrPhoneBackend
from .forms import ConfirmPasswordForm, EmailForm, LoginForm, ProfileForm, RegisterForm
from .models import Consent, LoginAttempt, User, UserToken

BACKEND = 'accounts.backends.EmailOrPhoneBackend'


def send_verification_email(request, user):
    raw = UserToken.issue(user, UserToken.Type.VERIFY_EMAIL, settings.EMAIL_VERIFY_HOURS)
    link = request.build_absolute_uri(reverse('accounts:verify', args=[raw]))
    body = render_to_string('accounts/email/verify.txt', {'user': user, 'link': link,
                                                          'hours': settings.EMAIL_VERIFY_HOURS})
    send_mail('ยืนยันอีเมลสำหรับ BedCare', body, None, [user.email])


def too_many_failures(ip, action=LoginAttempt.Action.LOGIN):
    since = timezone.now() - timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
    return LoginAttempt.objects.filter(ip_address=ip, action=action, success=False,
                                       created_at__gte=since).count() >= settings.LOGIN_MAX_FAILURES


def register(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = RegisterForm(request.POST or None)
    if request.method == 'POST':
        ip = client_ip(request) or '0.0.0.0'
        if too_many_failures(ip, LoginAttempt.Action.REGISTER):
            messages.error(request, 'ลองหลายครั้งเกินไป กรุณารอสักครู่แล้วลองใหม่')
        elif form.is_valid():
            with transaction.atomic():
                user = form.save()
                for ctype in (Consent.Type.PRIVACY_POLICY, Consent.Type.HEALTH_DATA):
                    Consent.objects.create(user=user, consent_type=ctype, policy_version=settings.POLICY_VERSION)
                LoginAttempt.objects.create(ip_address=ip, identifier=user.email, action='register', success=True)
            send_verification_email(request, user)
            request.session['pending_email'] = user.email
            return redirect('accounts:verify_sent')
        else:
            LoginAttempt.objects.create(ip_address=ip, identifier=request.POST.get('email', '')[:191],
                                        action='register', success=False)
    return render(request, 'accounts/register.html', {'form': form})


def verify_sent(request):
    return render(request, 'accounts/verify_sent.html', {'email': request.session.get('pending_email')})


def verify_email(request, token):
    t = UserToken.lookup(token, UserToken.Type.VERIFY_EMAIL)
    if t is None or t.used_at is not None:
        return render(request, 'accounts/verify_invalid.html', {'reason': 'invalid'}, status=400)
    if not t.is_usable:
        return render(request, 'accounts/verify_invalid.html', {'reason': 'expired'}, status=400)
    user = t.user
    now = timezone.now()
    t.used_at = now
    t.save(update_fields=['used_at'])
    if user.status == User.Status.UNVERIFIED:
        user.status = User.Status.ACTIVE
    user.email_verified_at = now
    user.save(update_fields=['status', 'email_verified_at', 'updated_at'])
    login(request, user, backend=BACKEND)
    messages.success(request, 'ยืนยันอีเมลเรียบร้อย ยินดีต้อนรับสู่ BedCare')
    return redirect('home')


def resend_verification(request):
    form = EmailForm(request.POST or None, initial={'email': request.session.get('pending_email', '')})
    if request.method == 'POST' and form.is_valid():
        user = User.objects.filter(email__iexact=form.cleaned_data['email'],
                                   status=User.Status.UNVERIFIED, deleted_at__isnull=True).first()
        if user:
            send_verification_email(request, user)
        # ตอบเหมือนกันทุกกรณี ไม่บอกว่ามีบัญชีนี้หรือไม่
        messages.info(request, 'ถ้าอีเมลนี้สมัครไว้และยังไม่ยืนยัน ระบบได้ส่งลิงก์ใหม่ให้แล้ว')
        return redirect('accounts:login')
    return render(request, 'accounts/resend.html', {'form': form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect('home')
    form = LoginForm(request.POST or None)
    next_url = request.POST.get('next') or request.GET.get('next') or ''
    if request.method == 'POST' and form.is_valid():
        ip = client_ip(request) or '0.0.0.0'
        identifier = form.cleaned_data['identifier']
        if too_many_failures(ip):
            messages.error(request, f'เข้าสู่ระบบผิดหลายครั้ง กรุณารอ {settings.LOGIN_LOCK_MINUTES} นาทีแล้วลองใหม่')
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url})

        user = EmailOrPhoneBackend().authenticate(request, username=identifier,
                                                  password=form.cleaned_data['password'])
        ok = user is not None and user.status == User.Status.ACTIVE
        LoginAttempt.objects.create(ip_address=ip, identifier=identifier[:191], action='login', success=ok)

        if user is None:
            form.add_error(None, 'อีเมล/เบอร์โทร หรือรหัสผ่านไม่ถูกต้อง')
        elif user.status == User.Status.UNVERIFIED:
            request.session['pending_email'] = user.email
            form.add_error(None, 'บัญชียังไม่ได้ยืนยันอีเมล กรุณากดลิงก์ในอีเมล')
            return render(request, 'accounts/login.html', {'form': form, 'next': next_url, 'unverified': True})
        elif user.status == User.Status.SUSPENDED:
            form.add_error(None, 'บัญชีนี้ถูกระงับ กรุณาติดต่อผู้ดูแลระบบ')
        else:
            login(request, user, backend=BACKEND)
            request.session.set_expiry(60 * 60 * 24 * 30 if form.cleaned_data['remember'] else 0)
            if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()},
                                                             require_https=request.is_secure()):
                return redirect(next_url)
            return redirect('home')
    return render(request, 'accounts/login.html', {'form': form, 'next': next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, 'ออกจากระบบแล้ว')
    return redirect('home')


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == 'POST' and form.is_valid():
        form.save()
        messages.success(request, 'บันทึกโปรไฟล์แล้ว')
        return redirect('accounts:profile')
    return render(request, 'accounts/profile.html', {'form': form})


@login_required
def profile_image(request):
    from core.views import protected_file_response
    return protected_file_response(request.user.profile_image)


@login_required
def delete_account(request):
    user = request.user
    primary_of = PatientCaregiver.objects.filter(user=user, role='primary', removed_at__isnull=True,
                                                 patient__status='active').select_related('patient')
    form = ConfirmPasswordForm(user, request.POST or None)
    if request.method == 'POST' and not primary_of and form.is_valid():
        now = timezone.now()
        with transaction.atomic():
            PatientCaregiver.objects.filter(user=user, removed_at__isnull=True).update(removed_at=now)
            user.deleted_at = now
            user.is_active = False
            user.status = User.Status.SUSPENDED
            user.save(update_fields=['deleted_at', 'is_active', 'status', 'updated_at'])
            user.consents.filter(withdrawn_at__isnull=True).update(withdrawn_at=now)
        logout(request)
        messages.info(request, 'ลบบัญชีเรียบร้อยแล้ว')
        return redirect('home')
    return render(request, 'accounts/delete.html', {'form': form, 'primary_of': primary_of})


class PasswordResetView(auth_views.PasswordResetView):
    template_name = 'accounts/password_reset_form.html'
    email_template_name = 'accounts/email/password_reset.txt'
    subject_template_name = 'accounts/email/password_reset_subject.txt'
    success_url = reverse_lazy('accounts:password_reset_done')


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = 'accounts/password_reset_confirm.html'
    success_url = reverse_lazy('accounts:password_reset_complete')


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = 'accounts/password_change.html'
    success_url = reverse_lazy('accounts:profile')

    def form_valid(self, form):
        messages.success(self.request, 'เปลี่ยนรหัสผ่านแล้ว')
        return super().form_valid(form)
