# D:\quizapp\backend\quiz\views.py

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from .models import Quiz, Question, Answer ,CATEGORY_CHOICES, DIFFICULTY_CHOICES ,Result # or remove Result
from .decorators import role_required
from django.db.models import Q
from authentication.models import CustomUser
from decimal import Decimal
from django.utils import timezone

@login_required
@role_required(['USER'])
def home_dashboard(request):
    return render(request, "home_dashboard.html")

@login_required
@role_required(['USER'])
def progress_dashboard(request):
    quizzes = Quiz.objects.all()

    # Get query params
    selected_category = request.GET.get('category', '')  # e.g., 'PYTHON'
    selected_difficulty = request.GET.get('difficulty', '')  # e.g., 'BEGINNER'

    # Filter quizzes if params are provided
    if selected_category:
        quizzes = quizzes.filter(category=selected_category)
    if selected_difficulty:
        quizzes = quizzes.filter(difficulty=selected_difficulty)

    context = {
        'quizzes': quizzes,
        'categories': CATEGORY_CHOICES,
        'difficulties': DIFFICULTY_CHOICES,
        'selected_category': selected_category,
        'selected_difficulty': selected_difficulty,
    }
    return render(request, 'progress.html', context)



@login_required
@role_required(['CONTENT_CREATOR'])
def content_creator_dashboard(request):
    return render(request, "content_creator_dashboard.html")





def quiz_list_view(request):
    quizzes = Quiz.objects.filter(creator=request.user).prefetch_related('questions')
    return render(request, "quiz_list.html", {"quizzes": quizzes})


@login_required
def quiz_create_view(request):
    quiz_id = request.session.get('current_quiz_id')
    current_quiz = None
    
    if quiz_id:
        current_quiz = Quiz.objects.filter(id=quiz_id).first()

    if request.method == "POST":
        action = request.POST.get("action")
        
        # 1. Create Quiz if it doesn't exist
        if not current_quiz:
            title = request.POST.get("title")
            if title:
                current_quiz = Quiz.objects.create(
                    title=title,
                    category=request.POST.get("category", "GENERAL"),
                    difficulty=request.POST.get("difficulty", "BEGINNER"),
                    time_limit_minutes=int(request.POST.get("time_limit", 30)),
                    creator=request.user
                )
                request.session['current_quiz_id'] = current_quiz.id
            else:
                messages.error(request, "Quiz title is required.")
                return redirect("quiz_create")

        # 2. Add the Question
        if current_quiz:
            question_text = request.POST.get("question_text")
            question = Question.objects.create(
                quiz=current_quiz, 
                text=question_text
            )

            # 3. Dynamic Answers Logic
            option_texts = request.POST.getlist('option_text') # Saaray options ki list
            correct_index = request.POST.get('correct_answer') # Selected radio ki value

            for index, text in enumerate(option_texts, start=1):
                if text.strip(): # Khali text save nahi hoga
                    Answer.objects.create(
                        question=question,
                        text=text,
                        is_correct=(str(index) == str(correct_index))
                    )

            if action == "add_another":
                messages.success(request, "Question added! Add next one.")
                return redirect("quiz_create")
            else:
                if 'current_quiz_id' in request.session:
                    del request.session['current_quiz_id']
                messages.success(request, "Quiz saved successfully!")
                return redirect("quiz_list")

    existing_questions = []
    if current_quiz:
        existing_questions = Question.objects.filter(quiz=current_quiz).prefetch_related('answers')

    context = {
        "category_choices": CATEGORY_CHOICES,
        "difficulty_choices": DIFFICULTY_CHOICES,
        "title": "Create Quiz",
        "current_quiz": current_quiz,
        "existing_questions": existing_questions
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
    return render(request, "start_quiz.html", {"quiz": quiz})

@login_required
def submit_quiz_view(request, quiz_id):
    quiz = get_object_or_404(Quiz, id=quiz_id)
    questions = quiz.questions.all()

    score = 0
    total = questions.count()

    for q in questions:
        selected = request.POST.get(str(q.id))
        if selected:
            ans = Answer.objects.get(id=selected)
            if ans.is_correct:
                score += 1

    percent = (score / total) * 100

    result = Result.objects.create(
        user=request.user,
        quiz=quiz,
        score=score,
        percentage=percent
    )

    return redirect("quiz_result", result_id=result.id)







@login_required
def quiz_result_view(request, result_id):
   
    
    # 1. Retrieve the Result object
    result = get_object_or_404(Result, id=result_id, user=request.user)
    quiz = result.quiz
    
   
    total_questions = quiz.questions.count()
    
    
    POINTS_PER_QUESTION = 10
    base_points = result.score * POINTS_PER_QUESTION
    
    
    time_taken_minutes = 1  # Example: 1 minute taken
    time_taken_seconds = 37 # Example: 37 seconds taken
    # Placeholder values matching the screenshot (1:37 time = 97 seconds total)
    
    # Simulated Bonuses (Matching the screenshot values for demonstration)
    time_bonus = 46
    accuracy_bonus = 0
    
    # Total Points
    total_points_earned = base_points + time_bonus + accuracy_bonus
    
    # Correct and Incorrect Counts
    correct_count = result.score
    incorrect_count = total_questions - correct_count
    
    # Error Percentage (for the 'Incorrect' box)
    error_percentage = (incorrect_count / total_questions) * 100 if total_questions > 0 else 0

    
    context = {
        'result': result,
        'quiz': quiz,
        'total_questions': total_questions,
        
        # Points Breakdown
        'base_points': base_points,
        'time_bonus': time_bonus,        # Replace with actual calculation later
        'accuracy_bonus': accuracy_bonus,  # Replace with actual calculation later
        'total_points_earned': total_points_earned, # This will be used in the top summary
        
        # Stats Boxes
        'correct_count': correct_count,
        'incorrect_count': incorrect_count,
        'error_percentage': Decimal(error_percentage),
        'time_taken_minutes': time_taken_minutes, # Time taken (1:37 is 1 min, 37 sec)
        'time_taken_seconds': time_taken_seconds,
        'speed': 5, # Replace with actual calculation later
    }

    # Render the template
    return render(request, "quiz_result.html", context)