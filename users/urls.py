from django.urls import path
from .views import SendOTPView, UserRegisterView, SetEmailAndPasswordView

app_name = 'users'
urlpatterns = [
    path("auth/send-otp/", SendOTPView.as_view()),
    path("auth/register/", UserRegisterView.as_view()),
    path("set-email-password/", SetEmailAndPasswordView.as_view()),
]
