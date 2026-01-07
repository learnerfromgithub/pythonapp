# D:\quizapp\backend\quiz\views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Quiz, Question, Answer ,Result,UserAnswer,Achievement, UserAchievement, ResultShare,StreakFreeze
from authentication.models import Category, Difficulty
from .decorators import role_required
from django.db.models import Q
from authentication.models import CustomUser
from decimal import Decimal
from django.utils import timezone
from django.db.models import Avg, Count
from django.db import transaction
from django.db.models.functions import ExtractHour
from quizapp.utils.streaks import calculate_user_streak
from datetime import timedelta
from django.utils.timezone import now

@login_required
@role_required(['USER'])
def home_dashboard(request):
    return render(request, "home_dashboard.html")


def calculate_dynamic_attention_span(user):
    """
    Calculates realistic attention span in minutes.
    Uses user's quiz answers and detects focus drop after 3 consecutive wrong answers.
    """
    results = Result.objects.filter(user=user).prefetch_related('user_answers__question')
    session_spans = []

    for res in results:
        answers = res.user_answers.order_by('id')
        if not answers.exists():
            continue

        consecutive_wrong = 0
        span_seconds = 0

        for i, ua in enumerate(answers):
            if not ua.is_correct:
                consecutive_wrong += 1
            else:
                consecutive_wrong = 0

            # Focus drops after 3 wrongs in a row
            if consecutive_wrong >= 3:
                span_seconds = (i + 1) / len(answers) * res.duration_seconds
                break
        else:
            # No consecutive wrongs, use full quiz duration
            span_seconds = res.duration_seconds

        # Limit to quiz max time
        span_seconds = min(span_seconds, res.quiz.time_limit_minutes * 60)
        session_spans.append(span_seconds)

    if session_spans:
        # Average in minutes and clamp to realistic range
        attention_span_mins = round(sum(session_spans) / len(session_spans) / 60, 1)
        return max(2, min(attention_span_mins, 60))  # min 2 mins, max 60 mins
    return 2



def calculate_preferred_quiz_length(user):
    results = (
        Result.objects
        .filter(user=user)
        # We use the related name 'questions' to count how many questions each quiz has
        .annotate(q_count=Count('quiz__questions')) 
        .values('q_count')
        .annotate(avg_score=Avg('percentage'))
        .order_by('-avg_score')
    )

    if results.exists():
        # Return the question count of the length where the user performs best
        return results[0]['q_count']

    return 10  # Fallback default
@login_required
@role_required(['USER'])
def progress_dashboard(request):
    user = request.user

    # --- 0. Update Streak Achievements ---
    check_streak_achievement(user, grace_days=1)

    # --- 1. Quiz Filters (Learning Paths) ---
    quizzes = Quiz.objects.all()
    categories = Category.objects.all()
    difficulties = Difficulty.objects.all()

    selected_category_id = request.GET.get('quiz_category')
    selected_difficulty_id = request.GET.get('difficulty')
    only_unlocked = request.GET.get('only_unlocked') == 'on'

    if selected_category_id and selected_category_id.isdigit():
        quizzes = quizzes.filter(category_id=int(selected_category_id))
    if selected_difficulty_id and selected_difficulty_id.isdigit():
        quizzes = quizzes.filter(difficulty_id=int(selected_difficulty_id))
    if only_unlocked:
        quizzes = quizzes.filter(result__user=user).distinct()

    # --- 2. Analytics & Stats (existing logic) ---
    user_results = Result.objects.filter(user=user).select_related('quiz__category')
    results_list = list(user_results)

    stats_agg = user_results.aggregate(avg_acc=Avg('percentage'), total_attempts=Count('id'))
    avg_acc_float = float(stats_agg['avg_acc'] or 0)
    unique_quizzes_count = user_results.values('quiz').distinct().count()

    avg_efficiency = sum(r.get_efficiency_score() for r in results_list) / len(results_list) if results_list else 0
    confidence = round(avg_acc_float * 0.9)

    topic_performance = user_results.values('quiz__category__name').annotate(avg_pc=Avg('percentage'))
    weak_topics = [t for t in topic_performance if t['avg_pc'] < 50]

    # --- 3. Study Behavior & Predictions (existing logic) ---
    hourly_performance = (
        user_results.exclude(attempted_at=None)
        .annotate(hour=ExtractHour('attempted_at'))
        .values('hour').annotate(avg_score=Avg('percentage')).order_by('-avg_score')
    )

    peak_hour = "N/A"
    if hourly_performance.exists():
        hour = hourly_performance[0]['hour']
        peak_hour = f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"

    attention_span = calculate_dynamic_attention_span(user)
    preferred_quiz_length = calculate_preferred_quiz_length(user)

    seven_days_ago = timezone.now() - timezone.timedelta(days=7)
    recent_attempts = user_results.filter(attempted_at__gte=seven_days_ago).order_by('-attempted_at')[:5]
    recent_count = recent_attempts.count()
    
    improving = False
    if recent_count >= 2:
        improving = all(recent_attempts[i].percentage >= recent_attempts[i + 1].percentage for i in range(len(recent_attempts) - 1))

    if recent_count >= 5 and improving:
        motivation, m_color = "High", "text-success"
    elif recent_count >= 3:
        motivation, m_color = "Medium", "text-warning"
    else:
        motivation, m_color = "Low", "text-danger"

    raw_success_prob = (avg_acc_float * 0.7) + (avg_efficiency * 0.3)
    base_dropout_risk = 100 if unique_quizzes_count == 0 else max(0, 100 - (recent_count * 15) - (raw_success_prob * 0.2))
    span_penalty = max(0, (10 - attention_span) * 5)
    dropout_risk = min(100, round(base_dropout_risk + span_penalty))
    
    success_probability = min(100, round(raw_success_prob + (5 if motivation == "High" else 0)))
    learning_potential = min(100, round(avg_acc_float + (recent_count * 2)))
    recommendation_text = f"Review {weak_topics[0]['quiz__category__name']}" if weak_topics else "General Practice"

    # --- 4. Achievements & Gallery Filtering (existing logic) ---
    selected_ach_category = request.GET.get('ach_category', 'all')
    selected_rarity = request.GET.get('rarity', 'all')

    display_achievements = Achievement.objects.all()
    if selected_ach_category != 'all':
        display_achievements = display_achievements.filter(category=selected_ach_category)
    if selected_rarity != 'all':
        display_achievements = display_achievements.filter(rarity=selected_rarity)

    user_achievements_qs = UserAchievement.objects.filter(user=user)
    user_map = {ua.achievement_id: ua for ua in user_achievements_qs}

    achievements_data = []
    for ach in display_achievements:
        user_prog = user_map.get(ach.id)
        achievements_data.append({
            'details': ach,
            'unlocked': user_prog.unlocked if user_prog else False,
            'current_progress': user_prog.progress if user_prog else 0,
            'percent': user_prog.progress_percentage() if user_prog else 0,
        })

    total_ach_count = Achievement.objects.count()
    unlocked_count = user_achievements_qs.filter(unlocked=True).count()
    overall_percentage = int((unlocked_count / total_ach_count * 100)) if total_ach_count > 0 else 0

    # --- 5. Streak & Freeze Integration ---
    current_streak = calculate_user_streak(user, grace_days=1)
    freeze, _ = StreakFreeze.objects.get_or_create(user=user)
    freeze_tokens = freeze.tokens

    # --- 6. Final Context ---
    context = {
        # Performance Stats
        'accuracy': round(avg_acc_float, 1),
        'velocity': unique_quizzes_count,
        'efficiency': round(avg_efficiency),
        'confidence': confidence,
        'topic_performance': topic_performance,
        'recent_activity': recent_attempts,
        'peak_hour': peak_hour,
        'attention_span': attention_span,
        'preferred_quiz_length': preferred_quiz_length,
        'motivation': motivation,
        'motivation_color': m_color,
        'success_probability': success_probability,
        'learning_potential': learning_potential,
        'dropout_risk': round(dropout_risk),
        'recommended_quiz': recommendation_text,

        # Achievement Gallery
        'achievements': achievements_data,
        'unlocked_count': unlocked_count,
        'total_count': total_ach_count,
        'overall_percentage': overall_percentage,
        'achievement_categories': Achievement.CATEGORY_CHOICES,
        'rarities': Achievement.RARITY_CHOICES,
        'selected_category': selected_ach_category,
        'selected_rarity': selected_rarity,

        # Quiz Section
        'categories': categories,
        'difficulties': difficulties,
        'quizzes': quizzes,
        'only_unlocked': only_unlocked,

        # Streak Info
        'current_streak': current_streak,
        'freeze_tokens': freeze_tokens,

        # Legacy Stats Compatibility
        "stats": {
            "accuracy": round(avg_acc_float, 1),
            "streak": current_streak,
            "quizzes_taken": unique_quizzes_count,
            "total_time": round(attention_span * unique_quizzes_count),
        },
    }

    return render(request, "progress.html", context)


@login_required
@role_required(['CONTENT_CREATOR'])
def content_creator_dashboard(request):
    return render(request, "content_creator_dashboard.html")



@login_required
def quiz_list_view(request):
    quizzes = Quiz.objects.filter(creator=request.user).prefetch_related('questions')
    return render(request, "quiz_list.html", {"quizzes": quizzes})


@login_required
def quiz_create_view(request):
    quiz_id = request.session.get('current_quiz_id')
    current_quiz = Quiz.objects.filter(id=quiz_id).first() if quiz_id else None

    if request.method == "POST":
        action = request.POST.get("action")
        
        # 1. Create Quiz Header (if not already in session)
        if not current_quiz:
            title = request.POST.get("title")
            category_id = request.POST.get("category")
            difficulty_id = request.POST.get("difficulty")
            
            if title and category_id:
                current_quiz = Quiz.objects.create(
                    title=title,
                    description=request.POST.get("description", ""),
                    category_id=category_id, # Using ID from dropdown
                    difficulty_id=difficulty_id,
                    time_limit_minutes=int(request.POST.get("time_limit", 30)),
                    creator=request.user
                )
                request.session['current_quiz_id'] = current_quiz.id
            else:
                messages.error(request, "Title and Category are required!")
                return redirect("quiz_create")

        # 2. Add Question and Answers
        question_text = request.POST.get("question_text")
        if question_text:
            question = Question.objects.create(quiz=current_quiz, text=question_text)
            
            option_texts = request.POST.getlist('option_text')
            correct_index = request.POST.get('correct_answer') # Radio value (1, 2, 3...)

            for index, text in enumerate(option_texts, start=1):
                if text.strip():
                    Answer.objects.create(
                        question=question,
                        text=text,
                        is_correct=(str(index) == str(correct_index))
                    )

        # 3. Finalize or Continue
        if action == "add_another":
            messages.success(request, "Question added! Add another one.")
            return redirect("quiz_create")
        else:
            if 'current_quiz_id' in request.session:
                del request.session['current_quiz_id']
            messages.success(request, "Quiz successfully created!")
            return redirect("quiz_list")

    # Get data for dropdowns
    context = {
        "categories": Category.objects.all(),  
        "difficulties": Difficulty.objects.all(),
        "current_quiz": current_quiz,
        "existing_questions": Question.objects.filter(quiz=current_quiz) if current_quiz else []
    }
    return render(request, "quiz_create.html", context)

@login_required
def add_question_view(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)

    if request.method == "POST":
        text = request.POST.get("text")
        question = Question.objects.create(quiz=quiz, text=text)
        messages.success(request, "Question added! Now add answers.")
        return redirect("add_answer", question_id=question.id)

    return render(request, "add_question.html", {"quiz": quiz})




# quizapp/views.py

@login_required
def add_answer_view(request, question_id):
    # 1. Retrieve the Question object
    question = get_object_or_404(Question, id=question_id)

    if request.method == "POST":
        
        # FIX HERE: Use the custom related_name 'answers' instead of the default 'answer_set'
        if question.answers.exists(): # <-- CORRECTED LINE
            messages.error(request, "This question already has answers. Please edit them instead.")
            # Ensure the redirect name is correct for the current view
            return redirect("add_answer_view", question_id=question.id)

        # 2. Get the name of the correct option (e.g., 'option_2')
        correct_option_name = request.POST.get("correct_answer")
        
        # 3. Get Question Points and save them to the Question object
        question_points = request.POST.get("question_points")
        if question_points and hasattr(question, 'points'): # Check if 'points' field exists
            try:
                question.points = int(question_points)
                question.save()
            except (ValueError, TypeError):
                 pass

        # 4. Loop through the four options and create four Answer objects
        # ... (rest of the logic remains the same)
        saved_count = 0
        for i in range(1, 5):
            option_name = f'option_{i}'
            answer_text = request.POST.get(option_name)
            
            if answer_text:
                is_correct = (correct_option_name == option_name)
                
                # Save the Answer object
                Answer.objects.create(
                    question=question,
                    text=answer_text,
                    is_correct=is_correct
                )
                saved_count += 1
        
        # ... (messages and routing logic) ...
        if saved_count == 4:
            messages.success(request, f"4 Answers and points for Question '{question.text}' saved successfully!")
        else:
             messages.error(request, "Could not save all four answers. Ensure all option fields are filled.")
        
        if "finish_question" in request.POST:
            return redirect("add_question", quiz_id=question.quiz.id) 

    # --- GET Request: Render the Form ---
    context = {
        "question": question, 
        "title": "Add Question Answers",
    }
    return render(request, "add_answer.html", context)




@login_required
def start_quiz_view(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    
    # 1. Jab user is page par aaye (GET request), hum naya Result banayenge
    # Isse start_time save ho jayega.
    # Hum score=-1 ya koi aisi condition rakh sakte hain check karne ke liye
    result, created = Result.objects.get_or_create(
        user=request.user,
        quiz=quiz,
        score=0, # Initial score 0
        defaults={'start_time': timezone.now()}
    )

    # Agar result pehle se tha aur wo finished nahi hai, toh hum purana start_time hi rakhenge
    if not created and not result.start_time:
        result.start_time = timezone.now()
        result.save()

    return render(request, "start_quiz.html", {"quiz": quiz, "result": result})

from datetime import timedelta
from django.utils.timezone import now
from quizapp.models import Result, UserAchievement, Achievement

def calculate_user_streak(user, grace_days=1):
    """
    Calculate streak with optional grace period.
    - streak resets only if user misses more than `grace_days`
    - default grace_days = 1 (like Duolingo)
    """

    results = (
        Result.objects
        .filter(user=user, attempted_at__isnull=False)
        .order_by('-attempted_at')
        .values_list('attempted_at', flat=True)
    )

    if not results:
        return 0

    streak = 0
    today = now().date()
    expected_date = today
    missed_days = 0

    for dt in results:
        attempt_date = dt.date()

        if attempt_date == expected_date:
            streak += 1
        else:
            # calculate how many days were missed
            days_missed = (expected_date - attempt_date).days

            if days_missed <= grace_days:
                streak += 1  # still count due to grace period
                missed_days += days_missed
            else:
                break  # streak breaks

        expected_date = attempt_date - timedelta(days=1)

    return streak

def check_streak_achievement(user, grace_days=1):
    """
    Update user's streak achievements with grace period.
    """
    streak_count = calculate_user_streak(user, grace_days=grace_days)

    achievements = Achievement.objects.filter(category='streaks')

    for ach in achievements:
        ua, created = UserAchievement.objects.get_or_create(user=user, achievement=ach)

        if ua.unlocked:
            continue

        ua.progress = streak_count

        if streak_count >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = now()

        ua.save()






def check_streak_achievement(user, grace_days=1):
    """
    Update user's streak achievements with grace period.
    """
    streak_count = calculate_user_streak(user, grace_days=grace_days)

    achievements = Achievement.objects.filter(category='streaks')

    for ach in achievements:
        ua, created = UserAchievement.objects.get_or_create(user=user, achievement=ach)

        if ua.unlocked:
            continue

        ua.progress = streak_count

        if streak_count >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = now()

        ua.save()




def check_accuracy_achievement(result):
    achievements = Achievement.objects.filter(category='accuracy')

    for ach in achievements:
        ua, _ = UserAchievement.objects.get_or_create(
            user=result.user,
            achievement=ach
        )

        if ua.unlocked:
            continue

        ua.progress = int(result.percentage)

        if result.percentage >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = timezone.now()

        ua.save()
def check_speed_achievement(result):
    time_taken = int(result.duration_seconds)

    achievements = Achievement.objects.filter(category='speed')

    for ach in achievements:
        ua, _ = UserAchievement.objects.get_or_create(
            user=result.user,
            achievement=ach
        )

        if ua.unlocked:
            continue

        ua.progress = time_taken

        if time_taken <= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = timezone.now()

        ua.save()
def check_dedication_achievement(user):
    total_attempts = Result.objects.filter(user=user).count()

    achievements = Achievement.objects.filter(category='dedication')

    for ach in achievements:
        ua, _ = UserAchievement.objects.get_or_create(
            user=user,
            achievement=ach
        )

        if ua.unlocked:
            continue

        ua.progress = total_attempts

        if total_attempts >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = timezone.now()

        ua.save()
from django.db.models import Avg

def check_mastery_achievement(user, quiz_category):
    avg_score = (
        Result.objects
        .filter(user=user, quiz__category=quiz_category)
        .aggregate(avg=Avg('percentage'))['avg'] or 0
    )

    achievements = Achievement.objects.filter(category='mastery')

    for ach in achievements:
        ua, _ = UserAchievement.objects.get_or_create(
            user=user,
            achievement=ach
        )

        if ua.unlocked:
            continue

        ua.progress = int(avg_score)

        if avg_score >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = timezone.now()

        ua.save()
def check_social_achievement(user):
    total_shares = ResultShare.objects.filter(user=user).count()

    achievements = Achievement.objects.filter(category='social')

    for ach in achievements:
        ua, _ = UserAchievement.objects.get_or_create(
            user=user,
            achievement=ach
        )

        if ua.unlocked:
            continue

        ua.progress = total_shares

        if total_shares >= ach.target_value:
            ua.unlocked = True
            ua.unlocked_at = timezone.now()

        ua.save()

        


@login_required
def take_quiz_view(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)

    if request.method == 'POST':
        result = Result.objects.filter(
            user=request.user,
            quiz=quiz,
            score=0
        ).order_by('-id').first()

        if result:
            for question in quiz.questions.all():
                answer_id = request.POST.get(f"question_{question.id}")
                if answer_id:
                    selected_answer = Answer.objects.get(id=answer_id)
                    UserAnswer.objects.create(
                        result=result,
                        question=question,
                        selected_answer=selected_answer
                    )

            result.attempted_at = timezone.now()
            result.save()
            result.calculate_results()

            # ✅ ACHIEVEMENT CHECKS (HERE)
            check_streak_achievement(request.user)
            check_accuracy_achievement(result)
            check_speed_achievement(result)
            check_dedication_achievement(request.user)
            check_mastery_achievement(request.user, result.quiz.category)
            

            return redirect('quiz_result', result_id=result.id)

    return redirect('start_quiz', quiz_id=quiz_id)

@login_required
def quiz_result_view(request, result_id):
    result = get_object_or_404(Result, id=result_id, user=request.user)
    quiz = result.quiz
    total_questions = quiz.questions.count()

    # 1. Prepare user answers with correct answer for each question
    # This matches the {% for ua in user_answers %} loop in your template
    user_answers_list = []
    for ua in result.user_answers.select_related('question', 'selected_answer'):
        correct_answer = ua.question.answers.filter(is_correct=True).first()
        user_answers_list.append({
            'question': ua.question,
            'selected_answer': ua.selected_answer,
            'is_correct': ua.is_correct,
            'correct_answer': correct_answer
        })

    # 2. Calculate Time Taken (Using attempted_at as the end time)
    total_seconds = 0
    if result.start_time and result.attempted_at:
        duration = result.attempted_at - result.start_time
        total_seconds = max(0, int(duration.total_seconds()))

    time_taken_minutes = total_seconds // 60
    time_taken_seconds = total_seconds % 60

    # 3. Points & Bonuses Logic
    # Base points: number of correct answers (result.score) * 10
    POINTS_PER_QUESTION = 10
    base_points = result.score * POINTS_PER_QUESTION
    
    # Time Bonus: logic based on your previous code
    time_limit_secs = quiz.time_limit_minutes * 60
    time_bonus = 0
    if total_seconds < time_limit_secs and result.score > 0:
        time_bonus = int((time_limit_secs - total_seconds) / 10) * 2

    # Accuracy Bonus: 50 points for 100% accuracy
    accuracy_bonus = 50 if result.percentage == 100 else 0
    
    total_points_earned = base_points + time_bonus + accuracy_bonus

    # 4. Stats for the cards
    correct_count = result.score
    incorrect_count = total_questions - correct_count
    
    error_percentage = 0
    if total_questions > 0:
        error_percentage = (incorrect_count / total_questions) * 100
        
    speed = 0
    if total_seconds > 0:
        # Questions per minute
        speed = round(total_questions / (total_seconds / 60), 1)

    context = {
        'result': result,
        'quiz': quiz,
        'user_answers': user_answers_list,
        'total_questions': total_questions,
        'base_points': base_points,
        'time_bonus': time_bonus,
        'accuracy_bonus': accuracy_bonus,
        'total_points_earned': total_points_earned,
        'correct_count': correct_count,
        'incorrect_count': incorrect_count,
        'error_percentage': Decimal(error_percentage),
        'time_taken_minutes': time_taken_minutes,
        'time_taken_seconds': time_taken_seconds,
        'speed': speed,
    }

    return render(request, "quiz_result.html", context)



# def calculate_dynamic_attention_span(user):
#     """
#     Estimates user's average attention span across quizzes in minutes.
#     - Caps max focus per quiz to 60 minutes.
#     - Reduces session time if 3 consecutive wrong answers occur.
#     """
#     MAX_FOCUS_PER_QUIZ = 60 * 60  # 60 minutes in seconds
#     results = Result.objects.filter(user=user).prefetch_related('user_answers__question')
#     session_spans = []

#     for res in results:
#         # Base session time: min(total quiz time, quiz time limit, max focus)
#         session_time = min(res.duration_seconds, res.quiz.time_limit_minutes * 60, MAX_FOCUS_PER_QUIZ)
        
#         answers = list(res.user_answers.order_by('id'))
#         consecutive_wrong = 0

#         if answers:
#             for i, ua in enumerate(answers):
#                 if not ua.is_correct:
#                     consecutive_wrong += 1
#                 else:
#                     consecutive_wrong = 0

#                 # Reduce session time if 3 wrong answers in a row
#                 if consecutive_wrong >= 3:
#                     session_time = min((i + 1) / len(answers) * session_time, MAX_FOCUS_PER_QUIZ)
#                     break

#         session_spans.append(session_time)

#     if session_spans:
#         # Average attention span across all quizzes, convert to minutes
#         attention_span = round(sum(session_spans) / len(session_spans) / 60, 1)
#         return attention_span

#     return 0



# @login_required
# def learning_analytics(request):
#     user_results = Result.objects.filter(user=request.user).select_related('quiz__category', 'quiz__difficulty')
    
#     # --- Overview & Performance Data ---
#     stats = user_results.aggregate(avg_acc=Avg('percentage'), total_attempts=Count('id'))
#     avg_acc_float = float(stats['avg_acc'] or 0)
#     total_attempts = user_results.values('quiz').distinct().count()


#     results_list = list(user_results)
#     avg_efficiency = round(sum(r.get_efficiency_score() for r in results_list) / len(results_list), 1) if results_list else 0

#     topic_perf = user_results.values('quiz__category__name').annotate(avg_pc=Avg('percentage'))
#     strong_topics = [t for t in topic_perf if t['avg_pc'] >= 75]
#     weak_topics = [t for t in topic_perf if t['avg_pc'] < 50]

#     # --- Behavior Logic ---
#     hourly_perf = user_results.annotate(hour=ExtractHour('attempted_at')).values('hour').annotate(avg_score=Avg('percentage')).order_by('-avg_score')
#     peak_hour = "N/A"
#     if hourly_perf:
#         hour = hourly_perf[0]['hour']
#         peak_hour = f"{hour % 12 or 12} {'AM' if hour < 12 else 'PM'}"

#     # --- Attention Span ---
#     attention_span_mins = round(calculate_dynamic_attention_span(request.user), 1)

#     avg_quiz_length = user_results.annotate(q_count=Count('quiz__questions')).aggregate(avg_q=Avg('q_count'))['avg_q']
#     preferred_length = round(avg_quiz_length) if avg_quiz_length else 0

#     recent_count = user_results.filter(attempted_at__gte=timezone.now() - timezone.timedelta(days=7)).count()
#     if recent_count > 5:
#         motivation, m_color = "High", "text-success"
#     elif recent_count > 2:
#         motivation, m_color = "Medium", "text-warning"
#     else:
#         motivation, m_color = "Low", "text-danger"

#     # --- Predictions ---
#     success_probability = round((avg_acc_float * 0.7) + (avg_efficiency * 0.3))
#     learning_potential = min(100, round(avg_acc_float + recent_count * 2))
#     dropout_risk = max(0, 100 - recent_count * 15 - success_probability * 0.2) if total_attempts else 100

#     recommendation_text = "General Practice"
#     if weak_topics:
#         recommendation_text = f"Review {weak_topics[0]['quiz__category__name']}"
#     elif avg_acc_float > 80:
#         recommendation_text = "Challenge: Advanced Level Quiz"

#     context = {
#         'accuracy': round(avg_acc_float, 1),
#         'velocity': total_attempts,
#         'efficiency': avg_efficiency,
#         'confidence': round(avg_acc_float * 0.9),
#         'strong_topics': strong_topics,
#         'weak_topics': weak_topics,
#         'peak_hour': peak_hour,
#         'attention_span': attention_span_mins,
#         'preferred_length': preferred_length,
#         'motivation': motivation,
#         'motivation_color': m_color,
#         'success_probability': round(success_probability),
#         'learning_potential': learning_potential,
#         'dropout_risk': round(dropout_risk),
#         'recommended_quiz': recommendation_text,
#     }
#     return render(request, 'analytics.html', context)


# @login_required
# def achievement_gallery(request):
#     """
#     Display the Achievement Gallery with user progress, filtering, and overall stats.
#     """
#     user = request.user

#     # --- 1. Fetch all achievements and user's progress ---
#     all_achievements = Achievement.objects.all()
#     user_achievements = UserAchievement.objects.filter(user=user)
#     user_map = {ua.achievement_id: ua for ua in user_achievements}  # For fast lookup

#     # --- 2. Get filter parameters from URL ---
#     selected_category = request.GET.get('category', 'all')
#     selected_rarity = request.GET.get('rarity', 'all').lower()  # Ensure lowercase for model field

#     # --- 3. Apply filters ---
#     if selected_category != 'all':
#         all_achievements = all_achievements.filter(category=selected_category)
#     if selected_rarity != 'all':
#         all_achievements = all_achievements.filter(rarity=selected_rarity)

#     # --- 4. Global progress stats ---
#     total_count = Achievement.objects.count()
#     unlocked_count = user_achievements.filter(unlocked=True).count()
#     overall_percentage = int((unlocked_count / total_count * 100)) if total_count > 0 else 0

#     # --- 5. Prepare achievements data for template ---
#     achievements_data = []
#     for ach in all_achievements:
#         ua = user_map.get(ach.id)  # Get user's progress if exists
#         percent = 0
#         if ua:
#             # Safely calculate progress percentage (avoid division by zero)
#             if ach.target_value > 0:
#                 percent = min(100, int((ua.progress / ach.target_value) * 100))
#             else:
#                 percent = 100

#         achievements_data.append({
#             'details': ach,
#             'unlocked': ua.unlocked if ua else False,
#             'current_progress': ua.progress if ua else 0,
#             'percent': percent,
#         })

#     context = {
#         'achievements': achievements_data,
#         'unlocked_count': unlocked_count,
#         'total_count': total_count,
#         'overall_percentage': overall_percentage,
#         'selected_category': selected_category,
#         'selected_rarity': selected_rarity,
#         'categories': Achievement.CATEGORY_CHOICES,
#         'rarities': Achievement.RARITY_CHOICES,
#     }

#     return render(request, "achievement_gallery.html", context)
