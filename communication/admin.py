from django.contrib import admin

from .models import Question, QuestionMessage, Recommendation, RecommendationAck

for m in (Recommendation, RecommendationAck, Question, QuestionMessage):
    admin.site.register(m)
