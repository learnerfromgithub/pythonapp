# ===== serializers.py =====
from rest_framework import serializers
from .models import Quiz, Question, Answer,Result

class AnswerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Answer
        fields = ['id', 'question', 'text', 'is_correct']
        read_only_fields = ['id']

class QuestionSerializer(serializers.ModelSerializer):
    answers = AnswerSerializer(many=True, read_only=True)

    class Meta:
        model = Question
        fields = ['id', 'quiz', 'text', 'answers']
        read_only_fields = ['id', 'answers']

class QuizSerializer(serializers.ModelSerializer):
    creator_username = serializers.ReadOnlyField(source='creator.username')
    questions = QuestionSerializer(many=True, read_only=True)

    class Meta:
        model = Quiz
        fields = [
            'id', 'title', 'description', 'category', 'difficulty',
            'time_limit_minutes', 'creator', 'creator_username',
            'is_published', 'created_at', 'questions',
        ]
        read_only_fields = ['id', 'creator', 'created_at', 'questions']

class ResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = Result
        fields = "__all__"