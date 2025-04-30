from django.urls import path
from .views import SendOTP

app_name = 'users'
urlpatterns = [
    path("auth/send-otp/", SendOTP.as_view()),
]
