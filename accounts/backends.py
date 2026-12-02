from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend


class EmailOrPhoneBackend(ModelBackend):
    """ล็อกอินด้วยอีเมลหรือเบอร์โทร 10 หลัก"""

    def authenticate(self, request, username=None, password=None, email=None, **kwargs):
        identifier = (username or email or '').strip()
        if not identifier or password is None:
            return None
        User = get_user_model()
        if '@' in identifier:
            user = User.objects.filter(email__iexact=identifier).first()
        else:
            user = User.objects.filter(phone=identifier.replace('-', '').replace(' ', '')).first()
        if user is None:
            User().set_password(password)  # ใช้เวลาเท่ากัน กันการเดาว่ามีบัญชีไหม
            return None
        if user.check_password(password) and self.user_can_authenticate(user):
            return user
        return None

    def user_can_authenticate(self, user):
        return super().user_can_authenticate(user) and user.deleted_at is None
