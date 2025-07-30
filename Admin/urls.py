from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import UserListViewSet,\
    UserInstallmentsView,\
    UserGradeListView,\
    UserTransactionListView,\
    ChargeWalletView,\
    AddressListView,\
    AddressCreateView,\
    AddressUpdateView,\
    AddressDeleteView,\
    TicketListView,\
    TransactionListView,\
    InstallmentListView,\
    TicketDetailView,\
    CreateUserView,\
    LoanListView


app_name = 'Admin'
urlpatterns = [
    path("user-installments/<int:user_id>/", UserInstallmentsView.as_view()),
    path("user-grades/<int:user_id>/", UserGradeListView.as_view()),
    path("user-transactions/<int:user_id>/", UserTransactionListView.as_view()),
    path("user-chargewallet/<int:user_id>/", ChargeWalletView.as_view()),
    path("user-addresses/<int:user_id>/", AddressListView.as_view()),
    path("user-addresses/create/<int:user_id>/", AddressCreateView.as_view()),
    path("user-addresses/update/<int:user_id>/<int:address_id>/", AddressUpdateView.as_view()),
    path("user-addresses/delete/<int:user_id>/<int:address_id>/", AddressDeleteView.as_view()),
    path("ticket/list", TicketListView.as_view()),
    path("ticket/<int:ticket_id>/", TicketDetailView.as_view()),
    path("transaction/list", TransactionListView.as_view()),
    path("installment/list", InstallmentListView.as_view()),
    path("users/create-user/", CreateUserView.as_view()),
    path("loans/list", LoanListView.as_view()),
    ]

router = DefaultRouter()
router.register(r'users', UserListViewSet, basename='admin-users')
urlpatterns += router.urls
