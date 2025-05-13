from django.urls import path
from .views import CreditRequestView,\
    CreditResultView,\
    SelectCreditAmountView,\
    CreateInstallmentsView,\
    UserInstallmentsView,\
    PaymentView

app_name = 'finance'
urlpatterns = [
    path("credit-request/", CreditRequestView.as_view()),
    path('credit-result/', CreditResultView.as_view()),
    path('select-credit-amount/', SelectCreditAmountView.as_view()),
    path('select-installments/', CreateInstallmentsView.as_view()),
    path('user-installments/', UserInstallmentsView.as_view()),
    path('credit-payment/', PaymentView.as_view()),
    ]
