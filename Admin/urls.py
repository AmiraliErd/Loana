from django.urls import path
from rest_framework.routers import DefaultRouter
from .views import UserListViewSet, TicketListView


app_name = 'finance'
urlpatterns = [
    path("ticket/list", TicketListView.as_view()),
    ]

router = DefaultRouter()
router.register(r'users', UserListViewSet, basename='admin-users')
urlpatterns += router.urls
