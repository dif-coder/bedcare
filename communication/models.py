"""กลุ่ม 6: การสื่อสารกับแพทย์"""

from django.conf import settings
from django.db import models

from core.models import SoftDeleteModel, TimeStampedModel
from professionals.models import RECOMMENDATION_CATEGORIES

User = settings.AUTH_USER_MODEL


class Recommendation(SoftDeleteModel):
    class Priority(models.TextChoices):
        NORMAL = 'normal', 'ปกติ'
        IMPORTANT = 'important', 'สำคัญ'
        URGENT = 'urgent', 'ด่วน'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='recommendations')
    professional = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    category = models.CharField(max_length=12, choices=RECOMMENDATION_CATEGORIES)
    priority = models.CharField(max_length=10, choices=Priority.choices, default=Priority.NORMAL)
    title = models.CharField(max_length=150)
    body = models.TextField()
    effective_until = models.DateField(null=True, blank=True)
    template = models.ForeignKey('professionals.RecommendationTemplate', on_delete=models.SET_NULL,
                                 null=True, blank=True)

    class Meta:
        db_table = 'recommendations'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'คำแนะนำจากแพทย์'

    def __str__(self):
        return self.title


class RecommendationAck(TimeStampedModel):
    class Type(models.TextChoices):
        ACKNOWLEDGED = 'acknowledged', 'รับทราบ'
        DONE = 'done', 'ทำตามแล้ว'

    recommendation = models.ForeignKey(Recommendation, on_delete=models.CASCADE, related_name='acks')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='+')
    ack_type = models.CharField(max_length=12, choices=Type.choices)

    class Meta:
        db_table = 'recommendation_acks'
        verbose_name = verbose_name_plural = 'การรับทราบคำแนะนำ'
        constraints = [models.UniqueConstraint(fields=['recommendation', 'user', 'ack_type'],
                                               name='uniq_recommendation_ack')]


class Question(TimeStampedModel):
    class Status(models.TextChoices):
        WAITING = 'waiting', 'รอคำตอบ'
        ANSWERED = 'answered', 'ตอบแล้ว'
        CLOSED = 'closed', 'ปิดแล้ว'

    patient = models.ForeignKey('patients.Patient', on_delete=models.CASCADE, related_name='questions')
    asked_by = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    professional = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    subject = models.CharField(max_length=150)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.WAITING)

    class Meta:
        db_table = 'questions'
        ordering = ['-created_at']
        verbose_name = verbose_name_plural = 'คำถามถึงแพทย์'

    def __str__(self):
        return self.subject


class QuestionMessage(TimeStampedModel):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='messages')
    sender = models.ForeignKey(User, on_delete=models.PROTECT, related_name='+')
    body = models.TextField()

    class Meta:
        db_table = 'question_messages'
        ordering = ['created_at']
        verbose_name = verbose_name_plural = 'ข้อความถาม-ตอบ'
