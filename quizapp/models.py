# quiz_app/models.py
from django.db import models
from authentication.models import CustomUser

# --- DEFINING CHOICES (Best practice for consistency) ---

# 1. Category/Language Choices
CATEGORY_CHOICES = (
    ('PYTHON', 'Python'),
    ('JAVA', 'Java'),
    ('C++', 'C++'),
    ('JAVASCRIPT', 'JavaScript'),
    ('HTML', 'HTML'),
    ('CSS', 'CSS'),
    ('DJANGO', 'Django'),
    ('SQL', 'SQL'),
    ('GENERAL', 'General Knowledge'),
)

# 2. Difficulty Choices
DIFFICULTY_CHOICES = (
    ('BEGINNER', 'Beginner'),
    ('INTERMEDIATE', 'Intermediate'),
    ('ADVANCED', 'Advanced'),
)


# --- 1. Quiz Model (Updated with Category and Difficulty) ---
class Quiz(models.Model):
    # Core Fields
    title = models.CharField(max_length=255, verbose_name="Quiz Title")
    description = models.TextField(blank=True, verbose_name="Quiz Description")

    # NEW: Category and Difficulty Fields
    category = models.CharField(
        max_length=50,
        choices=CATEGORY_CHOICES,
        default='GENERAL',
        verbose_name="Quiz Category/Language"
    )
    difficulty = models.CharField(
        max_length=15,
        choices=DIFFICULTY_CHOICES,
        default='BEGINNER',
        verbose_name="Difficulty Level"
    )

    # Time Limit
    time_limit_minutes = models.IntegerField(
        default=30, 
        verbose_name="Time Limit (Minutes)",
        help_text="Time allowed to complete the quiz."
    )
    
    # Creator
    creator = models.ForeignKey(
        CustomUser, 
        on_delete=models.CASCADE, 
        limit_choices_to={'role__in': ['ADMIN', 'CONTENT_CREATOR']}, 
        related_name='created_quizzes'
    )
    
    # State control
    is_published = models.BooleanField(default=False, verbose_name="Is Published")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.category} - {self.get_difficulty_display()})"
    
    class Meta:
        verbose_name_plural = "Quizzes"


# --- 2. Question Model ---
class Question(models.Model):
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE, related_name='questions')
    text = models.TextField(verbose_name="Question Text")

    def __str__(self):
        return f"Q: {self.text[:50]}..."


# --- 3. Answer Model ---
class Answer(models.Model):
    question = models.ForeignKey(Question, on_delete=models.CASCADE, related_name='answers')
    text = models.CharField(max_length=255, verbose_name="Answer Text")
    is_correct = models.BooleanField(default=False, verbose_name="Is Correct Answer")

    def __str__(self):
        return f"A: {self.text[:50]} ({'Correct' if self.is_correct else 'Incorrect'})"


# --- 4. Result Model (To store user scores) ---
class Result(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='quiz_results')
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    score = models.IntegerField(verbose_name="Final Score")
    percentage = models.DecimalField(max_digits=5, decimal_places=2, verbose_name="Percentage Score")
    attempted_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.username} scored {self.score} on {self.quiz.title}"