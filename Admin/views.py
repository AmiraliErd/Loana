from django.shortcuts import render, get_object_or_404
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from rest_framework import viewsets, status
from rest_framework.response import Response
from users.models import User
from finance.models import Ticket, Transaction, Installment, Penalty, Loan, UserGrade, UserWallet, Address
from .serializers import UserSerializer, TicketSerializer, InstallmentListSerializer, CreateUserSerializer, LoanListSerializer
from finance.serializers import TransactionSerializer, InstallmentSerializer, UserGradeSerializer, AddressSerializer
from .permissions import IsAdmin, IsAdminOrSupport
from .paginations import UserPagination, TicketPagination, TransactionPagination, InstallmentPagination, LoanPagination, UserGradePagination
from rest_framework import filters
from django.utils.dateparse import parse_date, parse_datetime
from django_filters.rest_framework import DjangoFilterBackend


class UserListViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by('id')
    serializer_class = UserSerializer
    permission_classes = [IsAdmin]
    pagination_class = UserPagination

    filter_backends = [DjangoFilterBackend, filters.SearchFilter]
    filterset_fields = ['good_customer']
    search_fields = ['first_name', 'last_name', 'phone_number']

    def destroy(self, request, *args, **kwargs):
        user = self.get_object()
        user.delete()
        return Response({"detail": "کاربر حذف شد."}, status=status.HTTP_200_OK)


class UserInstallmentsView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, user_id):
        status_filter = request.query_params.get('status')
        installments = Installment.objects.filter(loan__user_grade__user_id=user_id)

        if status_filter == 'unpaid':
            installments = installments.filter(status='unpaid').order_by('installment_number')
        elif status_filter == 'paid':
            installments = installments.filter(status='paid')

        paginator = InstallmentPagination()
        result_page = paginator.paginate_queryset(installments, request)
        serializer = InstallmentSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)


class UserGradeListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, user_id):
        queryset = UserGrade.objects.filter(user_id=user_id).order_by('-created_at')

        paginator = UserGradePagination()
        result_page = paginator.paginate_queryset(queryset, request)
        serializer = UserGradeSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)


class UserTransactionListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, user_id):
        queryset = Transaction.objects.filter(user_wallet__user_id=user_id).order_by('-created_at')

        paginator = TransactionPagination()
        result_page = paginator.paginate_queryset(queryset, request)
        serializer = TransactionSerializer(result_page, many=True)
        return paginator.get_paginated_response(serializer.data)


class ChargeWalletView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, user_id):
        amount = request.data.get("amount")

        try:
            user_wallet = UserWallet.objects.get(user_id=user_id, wallet__name="cash")
        except UserWallet.DoesNotExist:
            return Response({"error": "کیف پول یافت نشد"}, status=status.HTTP_404_NOT_FOUND)

        amount = float(amount)

        # شارژ کیف پول
        user_wallet.amount += amount
        user_wallet.save()

        Transaction.objects.create(
            user_wallet=user_wallet,
            amount=amount,
            type="charge",
            transaction_type="incremental",
            description="تراکنش برای شارژ کیف پول"
        )

        return Response({"message": "شارژ کیف پول با موفقیت انجام شد."})


class AddressListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request, user_id):
        addresses = Address.objects.filter(user__id=user_id)
        serializer = AddressSerializer(addresses, many=True)
        return Response(serializer.data)


class AddressCreateView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request, user_id):
        user = get_object_or_404(User, id=user_id)
        serializer = AddressSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save(user=user)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


class AddressUpdateView(APIView):
    permission_classes = [IsAdmin]

    def put(self, request, user_id, address_id):
        address = get_object_or_404(Address, id=address_id, user__id=user_id)
        serializer = AddressSerializer(address, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=400)


class AddressDeleteView(APIView):
    permission_classes = [IsAdmin]

    def delete(self, request, user_id, address_id):
        address = get_object_or_404(Address, id=address_id, user__id=user_id)
        address.delete()
        return Response(status=204)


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


class TicketDetailView(APIView):
    permission_classes = [IsAdminOrSupport]

    def get(self, request, ticket_id):
        ticket = get_object_or_404(Ticket.objects.prefetch_related("messages"), id=ticket_id)
        serializer = TicketSerializer(ticket)
        return Response(serializer.data)


class TransactionListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        transactions = Transaction.objects.select_related("user_wallet__user", "user_wallet__wallet").all()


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


class InstallmentListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        data = []

        users = User.objects.all()

        for user in users:
            installments = Installment.objects.filter(loan__user_grade__user=user, loan__status="in_progress")
            paid_count = installments.filter(status="paid").count()
            unpaid_installments = installments.filter(status="unpaid")

            for inst in unpaid_installments:
                inst.update_or_create_penalty()

            unpaid_count = unpaid_installments.count()

            # قسط این ماه
            current_installment = unpaid_installments.order_by("due_date").first()

            if not current_installment:
                # اگر همه اقساط پرداخت شده بودند یا قسط جاری پیدا نشد
                last_installment = installments.order_by("-due_date").first()
                amount_due = last_installment.amount_due if last_installment else 0
                due_date = last_installment.due_date.date() if last_installment and last_installment.due_date else None
            else:
                amount_due = current_installment.amount_due
                due_date = current_installment.due_date.date()

            # آخرین جریمه unpaid
            last_penalty = Penalty.objects.filter(installment=current_installment, status="unpaid").order_by("-date").first()
            penalty_amount = last_penalty.amount if last_penalty else "ندارد"

            data.append({
                "full_name": f"{user.first_name} {user.last_name}",
                "paid_count": paid_count,
                "unpaid_count": unpaid_count,
                "amount_due": amount_due,
                "due_date": due_date,
                "penalty": penalty_amount
            })

        paginator = InstallmentPagination()
        paginated_data = paginator.paginate_queryset(data, request)

        serializer = InstallmentListSerializer(paginated_data, many=True)
        return paginator.get_paginated_response(serializer.data)


class CreateUserView(APIView):
    permission_classes = [IsAdmin]

    def post(self, request):
        serializer = CreateUserSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = serializer.save()
            return Response({"detail": "کاربر با موفقیت ایجاد شد.", "user_id": user.id}, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoanListView(APIView):
    permission_classes = [IsAdmin]

    def get(self, request):
        loans = Loan.objects.prefetch_related("installments", "user_wallet__user").all()

        status = request.query_params.get("status")
        if status:
            loans = loans.filter(status=status)

        date = request.query_params.get("date")
        if date:
            date = parse_date(date)
            loans = loans.filter(created_at__date=date)


        # فیلتر بازه ای بر اساس گرم
        min_amount = request.query_params.get("min_amount")
        max_amount = request.query_params.get("max_amount")
        if min_amount:
            loans = loans.filter(amount__gte=float(min_amount))
        if max_amount:
            loans = loans.filter(amount__lte=float(max_amount))

        paginator = LoanPagination()
        paginated_loans = paginator.paginate_queryset(loans, request)
        serializer = LoanListSerializer(paginated_loans, many=True)

        return paginator.get_paginated_response(serializer.data)
