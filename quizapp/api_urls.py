# ===== quiz_app/api_urls.py =====
from rest_framework import routers
from django.urls import path, include
from .api_views import QuizViewSet, QuestionViewSet, AnswerViewSet, ResultViewSet

router = routers.DefaultRouter()
router.register(r'quizzes', QuizViewSet, basename='quiz')
router.register(r'questions', QuestionViewSet, basename='question')
router.register(r'answers', AnswerViewSet, basename='answer')
router.register(r'results', ResultViewSet, basename='result')

urlpatterns = [
    path('', include(router.urls)),  # ✅ Wrap router.urls with include
]
