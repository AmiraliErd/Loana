from django.urls import path
from .views import CreditRequestView,\
    CreditResultView,\
    SelectAmountAndInstallmentView,\
    UserInstallmentsView,\
    PaymentView,\
    UserGradeListView,\
    TransactionListView,\
    SellGoldView

app_name = 'finance'
urlpatterns = [
    path("credit-request/", CreditRequestView.as_view()),
    path('credit-result/', CreditResultView.as_view()),
    path('select-credit-amount-installment/', SelectAmountAndInstallmentView.as_view()),
    path('user-installments', UserInstallmentsView.as_view()),
    path('credit-payment/', PaymentView.as_view()),
    path("user-grades-list", UserGradeListView.as_view()),
    path("transactions-list", TransactionListView.as_view()),
    path("sell-gold/", SellGoldView.as_view()),
    ]
