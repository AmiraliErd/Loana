from django.urls import path
from .views import SendOTPView,\
    UserRegisterView,\
    SendEmailOtpView,\
    SetEmailPasswordView,\
    UserProfileView,\
    LoginCheckOtp,\
    ChangePasswordView,\
    PasswordLoginView,\
    LogoutView

app_name = 'users'
urlpatterns = [
    path("auth/send-otp/", SendOTPView.as_view()),
    path("auth/register/", UserRegisterView.as_view()),
    path("auth/login-check-otp/", LoginCheckOtp.as_view()),
    path("auth/send-email-otp/", SendEmailOtpView.as_view()),
    path("auth/2fa-login/", PasswordLoginView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("set-email-password/", SetEmailPasswordView.as_view()),
    path("change-password/", ChangePasswordView.as_view()),
    path("profile/", UserProfileView.as_view()),
]
