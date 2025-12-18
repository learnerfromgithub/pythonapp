# D:\quizapp\backend\backend\urls.py

from django.contrib import admin
from django.urls import path, include 

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('authentication.urls')),
    path('', include('quizapp.urls')), 
   path('api/auth/', include('authentication.api_urls')),

   
   path('api/', include('quizapp.api_urls')),
]
