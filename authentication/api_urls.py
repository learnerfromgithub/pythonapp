from django.urls import path
from .api_views import (
    UserListAPI,
    UserDetailAPI,
    UserCreateAPI,
    UserUpdateAPI,
    UserPatchAPI,
    LoginAPIView,
)

urlpatterns = [
    path('login/', LoginAPIView.as_view(), name='api_login'),
    path('users/', UserListAPI.as_view(), name='user_list'),
    path('users/<int:user_id>/', UserDetailAPI.as_view(), name='user_detail'),
    path('users/create/', UserCreateAPI.as_view(), name='user_create'),
    path('users/update/<int:user_id>/', UserUpdateAPI.as_view(), name='user_update'),
    path('users/patch/<int:user_id>/', UserPatchAPI.as_view(), name='user_patch'),
]
