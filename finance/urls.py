from django.urls import path
from .views import CreditRequestView, CreditResultView

app_name = 'finance'
urlpatterns = [
    path("credit-request/", CreditRequestView.as_view()),
    path('credit-result/', CreditResultView.as_view()),
    ]