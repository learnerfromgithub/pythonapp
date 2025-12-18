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



    # Role-Based Dashboards (Views are defined in authentication/views.py)
    path('dashboard/admin/', views.admin_dashboard, name='admin_dashboard'),
    path("approve-users/", views.approve_users, name="approve_users"),
    path("approve/<int:user_id>/", views.approve_user, name="approve_user"),
    path("deny/<int:user_id>/", views.deny_user, name="deny_user"),
    
]