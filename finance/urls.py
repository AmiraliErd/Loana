from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import CreditRequestView, CreditResultView, UserGradeListView,\
    SelectAmountAndInstallmentView, UserInstallmentsView, PaymentView,\
    TransactionListView, SellGoldView, BuyGoldView, ChargeWalletView, \
    GramToCashView, WalletBalanceView,\
    AddressViewSet, TicketListView, TicketView, MessageView,\
    CancelOverdueLoansView

app_name = 'finance'
urlpatterns = [
    path("credit-request/", CreditRequestView.as_view()),
    path('credit-result/', CreditResultView.as_view()),
    path('select-credit-amount-installment/', SelectAmountAndInstallmentView.as_view()),
    path('user-installments', UserInstallmentsView.as_view()),
    path('credit-payment/', PaymentView.as_view()),
    path("user-grades-list", UserGradeListView.as_view()),
    path("transactions-list", TransactionListView.as_view()),
    path("exchange/", GramToCashView.as_view()),
    path("sell-gold/", SellGoldView.as_view()),
    path("buy-gold/", BuyGoldView.as_view()),
    path("charge-wallet/", ChargeWalletView.as_view()),
    path('wallet/balance/', WalletBalanceView.as_view()),
    path("cancel-overdue-loans/", CancelOverdueLoansView.as_view()),
    path('send/ticket/', TicketView.as_view()),
    path('send/message/', MessageView.as_view()),
    path('ticket/list/', TicketListView.as_view()),
    ]

router = DefaultRouter()
router.register(r'address', AddressViewSet, basename='addresses')
urlpatterns += router.urls
