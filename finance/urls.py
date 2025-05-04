from django.urls import path
from .views import CreditRequestView, CreditResultView, SelectCreditAmountView

app_name = 'finance'
urlpatterns = [
    path("credit-request/", CreditRequestView.as_view()),
    path('credit-result/', CreditResultView.as_view()),
    path('select-credit-amount/', SelectCreditAmountView.as_view())
    ]