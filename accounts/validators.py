import re

from django.core.exceptions import ValidationError


class LetterAndDigitValidator:
    """รหัสผ่านต้องมีทั้งตัวอักษรและตัวเลข"""

    def validate(self, password, user=None):
        if not (re.search(r'[A-Za-z]', password) and re.search(r'\d', password)):
            raise ValidationError('รหัสผ่านต้องมีทั้งตัวอักษรภาษาอังกฤษและตัวเลข', code='letter_digit')

    def get_help_text(self):
        return 'รหัสผ่านต้องมีทั้งตัวอักษรภาษาอังกฤษและตัวเลข'
