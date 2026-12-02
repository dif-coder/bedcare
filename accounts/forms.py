from django import forms
from django.contrib.auth import password_validation

from .models import User


class RegisterForm(forms.ModelForm):
    password1 = forms.CharField(label='รหัสผ่าน', strip=False, widget=forms.PasswordInput(
        attrs={'autocomplete': 'new-password', 'minlength': 8}),
        help_text='อย่างน้อย 8 ตัว มีทั้งตัวอักษรภาษาอังกฤษและตัวเลข')
    password2 = forms.CharField(label='ยืนยันรหัสผ่าน', strip=False,
                                widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}))
    accept_privacy = forms.BooleanField(label='ยอมรับนโยบายความเป็นส่วนตัว (PDPA)')
    accept_health = forms.BooleanField(label='ยินยอมให้เก็บข้อมูลสุขภาพของผู้ป่วยที่ฉันดูแล')

    class Meta:
        model = User
        fields = ('full_name', 'email', 'phone')
        widgets = {
            'email': forms.EmailInput(attrs={'autocomplete': 'email'}),
            'phone': forms.TextInput(attrs={'inputmode': 'numeric', 'pattern': r'0\d{9}', 'maxlength': 10,
                                            'placeholder': '0812345678', 'autocomplete': 'tel'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['phone'].required = False

    def clean_email(self):
        email = self.cleaned_data['email'].strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError('อีเมลนี้ถูกใช้งานแล้ว')
        return email

    def clean_phone(self):
        return self.cleaned_data.get('phone') or None

    def clean(self):
        data = super().clean()
        p1, p2 = data.get('password1'), data.get('password2')
        if p1 and p2 and p1 != p2:
            self.add_error('password2', 'รหัสผ่านไม่ตรงกัน')
        elif p1:
            temp = User(email=data.get('email', ''), full_name=data.get('full_name', ''))
            try:
                password_validation.validate_password(p1, temp)
            except forms.ValidationError as e:
                self.add_error('password1', e)
        return data

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data['password1'])
        if commit:
            user.save()
        return user


class LoginForm(forms.Form):
    identifier = forms.CharField(label='อีเมลหรือเบอร์โทร', max_length=191,
                                 widget=forms.TextInput(attrs={'autocomplete': 'username', 'autofocus': True}))
    password = forms.CharField(label='รหัสผ่าน', strip=False,
                               widget=forms.PasswordInput(attrs={'autocomplete': 'current-password'}))
    remember = forms.BooleanField(label='จดจำฉันไว้ 30 วัน', required=False)


class EmailForm(forms.Form):
    email = forms.EmailField(label='อีเมล')


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('full_name', 'phone', 'backup_phone', 'province', 'profile_image')
        widgets = {
            'phone': forms.TextInput(attrs={'inputmode': 'numeric', 'pattern': r'0\d{9}', 'maxlength': 10}),
            'backup_phone': forms.TextInput(attrs={'inputmode': 'numeric', 'pattern': r'0\d{9}',
                                                   'maxlength': 10}),
            'profile_image': forms.FileInput(attrs={'accept': 'image/*'}),
        }

    def clean_phone(self):
        return self.cleaned_data.get('phone') or None


class ConfirmPasswordForm(forms.Form):
    password = forms.CharField(label='ยืนยันด้วยรหัสผ่าน', strip=False, widget=forms.PasswordInput)

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        if not self.user.check_password(self.cleaned_data['password']):
            raise forms.ValidationError('รหัสผ่านไม่ถูกต้อง')
        return self.cleaned_data['password']
