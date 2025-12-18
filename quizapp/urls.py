# D:\quizapp\backend\quiz\urls.py

from django.urls import path
from . import views 

urlpatterns = [
    # Main User Landing Page (The default redirect target)
    # path('', views.home_dashboard, name='home_dashboard'),
  path('dashboard/creator/', views.content_creator_dashboard, name='content_creator_dashboard'),

    # path('creator/dashboard/', views.creator_dashboard_view, name='creator_dashboard'),
    # path('creator/create/', views.quiz_create_view, name='quiz_create'),
    # path('creator/edit/<int:quiz_id>/', views.quiz_edit_view, name='quiz_edit'),
    # Add other quiz-related paths here


  

    path('creator/quizzes/', views.quiz_list_view, name='quiz_list'),

    path('creator/quizzes/create/', views.quiz_create_view, name='quiz_create'),
   path('creator/quizzes/<int:quiz_id>/add-question/', views.add_question_view, name='add_question'),
    path('creator/questions/<int:question_id>/add-answer/', views.add_answer_view, name='add_answer'),
    path("home-dashboard/", views.home_dashboard, name="home_dashboard"),
    path("progress-dashboard/", views.progress_dashboard, name="progress_dashboard"),
    path('quiz/<int:quiz_id>/start/', views.start_quiz_view, name='start_quiz'),
    path('quiz/<int:quiz_id>/submit/', views.submit_quiz_view, name='submit_quiz'),
    path('quiz/result/<int:result_id>/', views.quiz_result_view, name='quiz_result'),


]