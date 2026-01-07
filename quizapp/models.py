# quiz_app/models.py
from django.db import models
from authentication.models import CustomUser
from django.utils import timezone

# --- DEFINING CHOICES (Best practice for consistency) ---



class Quiz(models.Model):
    title = models.CharField(max_length=255, verbose_name="Quiz Title")
    description = models.TextField(blank=True, verbose_name="Quiz Description")

    category = models.ForeignKey('authentication.Category', on_delete=models.SET_NULL, null=True, blank=True)
    difficulty = models.ForeignKey('authentication.Difficulty', on_delete=models.SET_NULL, null=True, blank=True, default=1)


    time_limit_minutes = models.IntegerField(
        default=30,
        verbose_name="Time Limit (Minutes)",
        help_text="Time allowed to complete the quiz."
    )

    creator = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        limit_choices_to={'role__in': ['ADMIN', 'CONTENT_CREATOR']},
        related_name='created_quizzes'
    )

    is_published = models.BooleanField(default=False, verbose_name="Is Published")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.title} ({self.category} - {self.difficulty})"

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

class Result(models.Model):
    start_time = models.DateTimeField(null=True, blank=True)
    attempted_at = models.DateTimeField(null=True, blank=True)
    end_time = models.DateTimeField(null=True, blank=True)
    remaining_seconds = models.IntegerField(default=0)

    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE, related_name='quiz_results')
    quiz = models.ForeignKey(Quiz, on_delete=models.CASCADE)
    score = models.IntegerField(default=0)
    percentage = models.DecimalField(max_digits=5, decimal_places=2, default=0)

    @property
    def duration_seconds(self):
        """Calculates total time taken for the quiz."""
        if self.start_time and self.end_time:
            delta = self.end_time - self.start_time
            return delta.total_seconds()
        # If start_time or end_time is None, return 0 safely
        return 0

    def get_efficiency_score(self):
        """Calculates combined speed and accuracy score (Out of 100)."""
        if self.quiz.time_limit_minutes > 0:
            total_allowed_seconds = self.quiz.time_limit_minutes * 60
            time_factor = max(0, (total_allowed_seconds - self.duration_seconds) / total_allowed_seconds)
            accuracy_factor = float(self.percentage) / 100
            # Combo: 70% Accuracy weight, 30% Speed weight
            return round((accuracy_factor * 0.7 + time_factor * 0.3) * 100)
        return 0

    def calculate_time_bonus(self):
        """Calculates bonus for finishing early with >50% accuracy."""
        if not self.quiz.time_limit_minutes or self.percentage < 50:
            return 0

        total_allowed_secs = self.quiz.time_limit_minutes * 60
        time_saved = total_allowed_secs - self.duration_seconds

        if time_saved > 0:
            # 2 points for every 10 seconds saved
            return int((time_saved / 10) * 2)
        return 0

    def calculate_results(self):
        """Calculates score and saves timestamp."""
        answers = self.user_answers.all()
        total = self.quiz.questions.count()
        correct = answers.filter(is_correct=True).count()

        self.score = correct
        self.percentage = (correct / total) * 100 if total > 0 else 0

        if not self.attempted_at:
            self.attempted_at = timezone.now()

        self.end_time = timezone.now()
        self.save()


class UserAnswer(models.Model):
    # Link this to the specific Result session
    result = models.ForeignKey(Result, on_delete=models.CASCADE, related_name='user_answers')
    question = models.ForeignKey(Question, on_delete=models.CASCADE)
    selected_answer = models.ForeignKey(Answer, on_delete=models.CASCADE, null=True, blank=True)
    is_correct = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        # Automatically determine if the selected answer is correct before saving
        if self.selected_answer:
            self.is_correct = self.selected_answer.is_correct
        super().save(*args, **kwargs)

        


        # --- ACHIEVEMENT SYSTEM MODELS ---

class Achievement(models.Model):
    RARITY_CHOICES = [
        ('common', 'Common'),
        ('rare', 'Rare'),
        ('epic', 'Epic'),
        ('legendary', 'Legendary'),
    ]

    CATEGORY_CHOICES = [
        ('streaks', 'Streaks'),
        ('accuracy', 'Accuracy'),
        ('speed', 'Speed'),
        ('dedication', 'Dedication'),
        ('mastery', 'Mastery'),
        ('social', 'Social'),
    ]

    title = models.CharField(max_length=100)
    description = models.TextField(blank=True, null=True)

    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES)
    rarity = models.CharField(max_length=20, choices=RARITY_CHOICES)

    points = models.IntegerField(default=0)
    target_value = models.IntegerField(help_text="Required value to unlock")

    # 🖼️ Achievement Image (IMPORTANT)
    image = models.ImageField(
        upload_to="achievements/",
        null=True,
        blank=True
    )

    def __str__(self):
        return self.title

class UserAchievement(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    achievement = models.ForeignKey(Achievement, on_delete=models.CASCADE)
   
    progress = models.IntegerField(default=0)
    unlocked = models.BooleanField(default=False)
    unlocked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('user', 'achievement')

    # ✅ YAHAN paste karo
    def progress_percentage(self):
       target = self.achievement.target_value or 1

       percent = int((self.progress / target) * 100)
       return min(percent, 99)
          
       return 100

    
    
class ResultShare(models.Model):
    user = models.ForeignKey(CustomUser, on_delete=models.CASCADE)
    result = models.ForeignKey(Result, on_delete=models.CASCADE)
    shared_at = models.DateTimeField(auto_now_add=True)





class StreakFreeze(models.Model):
    user = models.OneToOneField(CustomUser, on_delete=models.CASCADE)
    tokens = models.PositiveIntegerField(default=0)

    def __str__(self):
        return f"{self.user.username} - {self.tokens} freeze token(s)"

    def use_token(self):
        if self.tokens > 0:
            self.tokens -= 1
            self.save()
            return True
        return False
