# D:\quizapp\backend\authentication\urls.py

from django.urls import path
from . import views 

urlpatterns = [
    # Auth Views
    path('register/', views.register_view, name='register'),
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('guest-signup/', views.guest_signup_view, name='guest_signup'),
    path("create-creator/",views.create_creator_view, name="create_creator"),
    path('categories/', views.category_list, name='category_list'),
    path('categories/create/', views.category_create, name='category_create'),


path('difficulties/', views.difficulty_list, name='difficulty_list'),
path('difficulties/create/', views.difficulty_create, name='difficulty_create'),
    # Role-Based Dashboards (Views are defined in authentication/views.py)
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path("approve-users/", views.approve_users, name="approve_users"),
    path("approve/<int:user_id>/", views.approve_user, name="approve_user"),
    path("deny/<int:user_id>/", views.deny_user, name="deny_user"),
    path('achievements/', views.achievement_list, name='achievement_list'),
    path('achievements/add/', views.achievement_create, name='achievement_create'),
    path('user-progress/', views.user_achievement_list, name='user_achievement_list'),
]