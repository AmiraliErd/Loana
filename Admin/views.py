from django.shortcuts import render
from rest_framework.views import APIView
from rest_framework import viewsets, status
from rest_framework.response import Response
from users.models import User
from finance.models import Ticket, Transaction
from .serializers import UserSerializer, TicketSerializer
from finance.serializers import TransactionSerializer
from .permissions import IsAdmin, IsAdminOrSupport
from .paginations import UserPagination, TicketPagination, TransactionPagination
from django.utils.dateparse import parse_date


class UserListViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by('id')
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]
    pagination_class = UserPagination

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        user.delete()
        return Response({"detail": "کاربر حذف شد."}, status=status.HTTP_200_OK)


class TicketListView(APIView):
    permission_classes = [IsAdminOrSupport]

    def get(self, request):
        tickets = Ticket.objects.all()

        title = request.GET.get('title')
        if title:
            tickets = tickets.filter(title=title)

        status = request.GET.get('status')
        if status == 'open':
            tickets = tickets.filter(is_closed=False)
        elif status == 'closed':
            tickets = tickets.filter(is_closed=True)

        date = request.GET.get('date')
        if date:
            date = parse_date(date)
            tickets = tickets.filter(created_at__date=date)

        sort_by = request.GET.get('sort')
        if sort_by == 'newest':
            tickets = tickets.order_by('-created_at')
        elif sort_by == 'oldest':
            tickets = tickets.order_by('created_at')

        paginator = TicketPagination()
        paginated_tickets = paginator.paginate_queryset(tickets, request)
        serializer = TicketSerializer(paginated_tickets, many=True)

        return paginator.get_paginated_response(serializer.data)


class TransactionListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        transactions = Transaction.objects.all()

        type = request.GET.get('type')
        if type == 'credit':
            transactions = transactions.filter(type="credit")
        elif type == 'installment':
            transactions = transactions.filter(type="installment")
        elif type == 'charge':
            transactions = transactions.filter(type="charge")

        status = request.GET.get('status')
        if status == 'successful':
            transactions = transactions.filter(status="successful")
        elif status == 'unsuccessful':
            transactions = transactions.filter(status="unsuccessful")
        elif status == 'unknown':
            transactions = transactions.filter(status="unknown")

        date = request.GET.get('date')
        if date:
            date = parse_date(date)
            transactions = transactions.filter(created_at__date=date)

        transaction_type = request.GET.get('transaction_type')
        if transaction_type == 'incremental':
            transactions = transactions.filter(transaction_type="incremental")
        elif transaction_type == 'decremental':
            transactions = transactions.filter(transaction_type="decremental")

        paginator = TransactionPagination()
        paginated_transactions = paginator.paginate_queryset(transactions, request)
        serializer = TransactionSerializer(paginated_transactions, many=True)

        return paginator.get_paginated_response(serializer.data)
