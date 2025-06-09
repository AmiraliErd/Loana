from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import UserListViewSet, TicketListView, TransactionListView, InstallmentListView, TicketDetailView


app_name = 'Admin'
urlpatterns = [
    path("ticket/list", TicketListView.as_view()),
    path("ticket/<int:ticket_id>/", TicketDetailView.as_view()),
    path("transaction/list", TransactionListView.as_view()),
    path("installment/list", InstallmentListView.as_view()),
    ]

router = DefaultRouter()
router.register(r'users', UserListViewSet, basename='admin-users')
urlpatterns += router.urls
