from django.shortcuts import render
from django.utils import timezone
from rest_framework import status, viewsets, permissions
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
import random
from datetime import timedelta
from dateutil.relativedelta import relativedelta
from finance.models import UserGrade, UserWallet, Loan, BankGrade, Installment, Transaction, Address, Penalty, Ticket, \
    TicketMessage
from finance.permissions import IsOwner
from finance.serializers import CreditRequestSerializer, InstallmentSerializer, UserGradeSerializer, \
    TransactionSerializer, AddressSerializer, TicketMessageSerializer
from rest_framework.pagination import PageNumberPagination
from django.db import transaction
from django.db import models


class CreditRequestView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        serializer = CreditRequestSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        result = serializer.save()
        return Response(result)


class CreditResultView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, *args, **kwargs):
        user = request.user

        try:
            user_grade = UserGrade.objects.get(user=user, status='in_progress')
        except UserGrade.DoesNotExist:
            return Response({"detail": "درخواست اعتبار فعالی یافت نشد."}, status=status.HTTP_404_NOT_FOUND)

        all_grades = list(BankGrade.objects.all())
        if not all_grades:
            return Response({"detail": "هیچ گرید بانکی ثبت نشده است."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        selected_bank_grade = random.choice(all_grades)
        grade_code = selected_bank_grade.grade

        user_grade.grade = selected_bank_grade
        user_grade.status = 'completed'
        user_grade.achieved_at = timezone.now()

        user_installments = Installment.objects.filter(loan__user_grade__user=user)

        if not user_installments.exists():
            user.good_customer = False
            user_grade.good_customer_level = "0%"
            user.save()
            if grade_code.startswith("A"):
                user_grade.max_amount = 10
            elif grade_code.startswith("B"):
                user_grade.max_amount = 7.5
            elif grade_code.startswith("C"):
                user_grade.max_amount = 5

        else:
            total_installments = user_installments.count()
            penalized_installments = user_installments.filter(penalty__isnull=False).count()
            penalty_ratio = penalized_installments / total_installments

            if penalty_ratio == 0:
                user.good_customer = True
                user_grade.good_customer_level = "100%"
                if grade_code.startswith("A"):
                    user_grade.max_amount = 20
                elif grade_code.startswith("B"):
                    user_grade.max_amount = 15
                elif grade_code.startswith("C"):
                    user_grade.max_amount = 10

            elif penalty_ratio <= 1/3:
                user.good_customer = True
                user_grade.good_customer_level = "75%"
                if grade_code.startswith("A"):
                    user_grade.max_amount = 17.5
                elif grade_code.startswith("B"):
                    user_grade.max_amount = 13.125
                elif grade_code.startswith("C"):
                    user_grade.max_amount = 8.75

            elif 1/3 < penalty_ratio <= 1/2:
                user.good_customer = True
                user_grade.good_customer_level = "50%"
                if grade_code.startswith("A"):
                    user_grade.max_amount = 15
                elif grade_code.startswith("B"):
                    user_grade.max_amount = 11.25
                elif grade_code.startswith("C"):
                    user_grade.max_amount = 7.5

            else:
                user.good_customer = False
                user_grade.good_customer_level = "0%"
                if grade_code.startswith("A"):
                    user_grade.max_amount = 10
                elif grade_code.startswith("B"):
                    user_grade.max_amount = 7.5
                elif grade_code.startswith("C"):
                    user_grade.max_amount = 5

        user_grade.save()
        user.save()

        return Response({
            "message": "اعتبارسنجی تا ۲۴ ساعت اعتبار دارد.",
            "grade": grade_code,
            "achieved_at": user_grade.achieved_at,
            "good_customer": user.good_customer,
            "good_customer_level": user_grade.good_customer_level,
            "max_amount": user_grade.max_amount
        })


class SelectAmountAndInstallmentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        amount = request.data.get("amount")
        num_installments = int(request.data.get("installments", 0))

        try:
            amount = float(amount)
            if amount <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "مقدار اعتبار باید یک عدد مثبت باشد."}, status=status.HTTP_400_BAD_REQUEST)

        user_grade = UserGrade.objects.filter(user=user, status='completed').order_by('-achieved_at').first()

        if not user_grade:
            return Response({"detail": "گرید اعتباری معتبری یافت نشد."}, status=status.HTTP_400_BAD_REQUEST)

        if not 1 <= num_installments <= 6:
            return Response({"detail": "لطفا تعداد اقساط را بین 1 تا 6 ماه انتخاب کنید"}, status=status.HTTP_400_BAD_REQUEST)

        max_amount = user_grade.max_amount

        if amount > max_amount:
            return Response({
                "detail": f"سقف اعتبار برای گرید شما {max_amount} گرم طلا است."
            }, status=status.HTTP_400_BAD_REQUEST)

        user_wallet = UserWallet.objects.get(user=user, wallet__name='gold')


        if Loan.objects.filter(user_grade__user=user, status='in_progress'):
            return Response({"detail": "شما هم اکنون یک درخواست درحال بررسی دارید"}, status=status.HTTP_400_BAD_REQUEST)

        else:
            user_wallet.blocked_amount = amount
            user_wallet.save()
            user_grade.is_accepted = True
            user_grade.save()

            loan = Loan.objects.create(
                user_wallet=user_wallet,
                user_grade=user_grade,
                amount=amount,
                status='in_progress'
            )

        # محاسبه مبلغ هر قسط
        gold_price = 8000000
        total_amount = amount * gold_price
        total_parts = num_installments + 1
        amount_due = total_amount / total_parts

        now = timezone.now()

        for i in range(1, total_parts + 1):
            if i == 1:  # پیش‌قسط
                due_date = now + timedelta(hours=12)
            else:  # اقساط بعدی
                due_date = now + relativedelta(months=i - 1)

            Installment.objects.create(
                loan=loan,
                installment_number=i,
                amount_due=amount_due,
                due_date=due_date,
            )

        return Response({
            "message": "میزان اعتبار و تعداد اقساط با موفقیت ثبت شدند.",
            "max_amount": max_amount,
        })


class UserInstallmentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')  # can be 'paid' or 'unpaid'
        user = request.user

        installments = Installment.objects.filter(loan__user_grade__user=user)

        if status_filter == 'unpaid':
            # فقط اولین قسط باز از وام رو می‌گیریم
            installment = installments.filter(status='unpaid').order_by('installment_number')
            serializer = InstallmentSerializer(installment, many=True)
        else:
            if status_filter == 'paid':
                installments = installments.filter(status='paid')
            serializer = InstallmentSerializer(installments, many=True)

        return Response(serializer.data)


class PaymentView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        type = request.data.get("type")
        installment_id = request.data.get("installment_id")

        if not type:
            return Response({"error": "دلیل پرداخت را وارد کنید"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user_wallet = UserWallet.objects.get(user=user, wallet__name="cash")
        except UserWallet.DoesNotExist:
            return Response({"error": "کیف پول یافت نشد"}, status=status.HTTP_404_NOT_FOUND)

        if type == "credit":
            amount = 50000

            # شارژ کیف پول
            user_wallet.amount += amount
            print("user wallet after charge:", user_wallet.amount)
            user_wallet.save()

            Transaction.objects.create(
                user_wallet=user_wallet,
                amount=amount,
                type="credit",
                transaction_type="decremental",
                description="پرداخت تستی برای درخواست اعتبار"
            )

            # کسر از کیف پول
            user_wallet.amount -= amount
            print("user wallet after discharge:", user_wallet.amount)
            user_wallet.save()

            return Response({"message": "پرداخت تستی با موفقیت انجام شد."})

        elif type == "installment":
            if not installment_id:
                return Response({"error": "شناسه قسط برای پرداخت قسط الزامی است."}, status=status.HTTP_400_BAD_REQUEST)

            try:
                installment = Installment.objects.get(id=installment_id)
            except Installment.DoesNotExist:
                return Response({"error": "قسط مورد نظر یافت نشد."}, status=status.HTTP_404_NOT_FOUND)

            if installment.loan.user_grade.user != user:
                return Response({"error": "شما مجاز به پرداخت این قسط نیستید."}, status=status.HTTP_403_FORBIDDEN)

            if installment.status == "paid":
                return Response({"message": "این قسط قبلاً پرداخت شده است."}, status=status.HTTP_400_BAD_REQUEST)

            installment.update_or_create_penalty()

            penalty = getattr(installment, "penalty", None)
            penalty_amount = penalty.amount if penalty else 0
            total_due = installment.amount_due + penalty_amount

            user_wallet.amount += total_due
            print("user wallet after charge:", user_wallet.amount)
            user_wallet.save()

            installment.mark_as_paid()

            Transaction.objects.create(
                user_wallet=user_wallet,
                amount=total_due,
                type="installment",
                transaction_type="decremental",
                description=f"پرداخت قسط شماره {installment.installment_number} از وام {installment.loan.id}"
            )

            user_wallet.amount -= total_due
            print("user wallet after discharge:", user_wallet.amount)
            user_wallet.save()

            if penalty:
                penalty.status = "paid"
                penalty.save()

            # اگر این قسط، آخرین قسط وام بود کیف پول طلا آزاد شود
            is_last_installment = not installment.loan.installments.filter(status="unpaid").exclude(id=installment.id).exists()

            if is_last_installment:
                gold_wallet = UserWallet.objects.get(user=user, wallet__name='gold')
                loan = Loan.objects.get(user_wallet=gold_wallet, status="in_progress")
                loan.status = "completed"
                loan.save()
                gold_wallet.blocked_amount -= loan.amount
                gold_wallet.amount += loan.amount
                gold_wallet.save()

            return Response({"message": "پرداخت قسط با موفقیت انجام شد."})

        else:
            return Response({"error": "نوع پرداخت نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)


class UserGradeListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        queryset = UserGrade.objects.filter(user=user).order_by('-created_at')

        paginator = PageNumberPagination()
        result = paginator.paginate_queryset(queryset, request)
        serializer = UserGradeSerializer(result, many=True)

        return paginator.get_paginated_response(serializer.data)


class TransactionListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        queryset = Transaction.objects.filter(user_wallet__user=user).order_by('-created_at')

        paginator = PageNumberPagination()
        result = paginator.paginate_queryset(queryset, request)
        serializer = TransactionSerializer(result, many=True)

        return paginator.get_paginated_response(serializer.data)


class GramToCashView(APIView):
    def post(self, request):
        gold_price = 8000000  # قیمت هر گرم طلا به تومان
        amount = request.data.get("amount")  # مقدار طلا به گرم
        cash_amount = request.data.get("cash_amount")  # مقدار پول به تومان

        if amount and cash_amount:
            return Response(
                {"error": "فقط یکی از مقادیر گرم طلا یا مبلغ را وارد کنید."},
                status=status.HTTP_400_BAD_REQUEST
            )

        if not amount and not cash_amount:
            return Response(
                {"error": "یا مقدار طلا یا مبلغ را وارد کنید."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            if amount:
                amount = float(amount)
                if amount <= 0:
                    raise ValueError
                cash_equivalent = amount * gold_price
                return Response({
                    "gram": round(amount, 2),
                    "toman": round(cash_equivalent)
                })

            if cash_amount:
                cash_amount = float(cash_amount)
                if cash_amount <= 0:
                    raise ValueError
                gold_equivalent = cash_amount / gold_price
                return Response({
                    "toman": round(cash_amount),
                    "gram": round(gold_equivalent, 2)
                })

        except ValueError:
            return Response(
                {"error": "مقدار وارد شده نامعتبر است."},
                status=status.HTTP_400_BAD_REQUEST
            )


class SellGoldView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        gold_price = 8000000
        amount = request.data.get("amount")
        cash_amount = request.data.get("cash_amount")

        if amount and cash_amount:
            return Response({"error": "فقط یکی از مقادیر گرم طلا یا مبلغ را وارد کنید"},
                            status=status.HTTP_400_BAD_REQUEST)

        if not amount and not cash_amount:
            return Response({"error": "یا مقدار طلا یا مبلغ دریافتی باید وارد شود."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            if amount:
                amount = float(amount)
                if amount <= 0:
                    raise ValueError
            elif cash_amount:
                cash_amount = float(cash_amount)
                if cash_amount <= 0:
                    raise ValueError
                amount = cash_amount / gold_price
        except ValueError:
            return Response({"error": "مقدار وارد شده نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)

        gold_wallet = UserWallet.objects.get(user=user, wallet__name="gold")
        cash_wallet = UserWallet.objects.get(user=user, wallet__name="cash")

        if amount > gold_wallet.amount:
            return Response({"error": "مقدار طلای کیف پول شما کافی نیست"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            received_cash = amount * gold_price

            gold_wallet.amount -= amount
            gold_wallet.save()

            cash_wallet.amount += received_cash
            cash_wallet.save()

            Transaction.objects.create(
                user_wallet=cash_wallet,
                amount=received_cash,
                transaction_type="incremental",
                description=f"نقد کردن {gold_wallet.amount} طلا"
            )

        return Response({
            "message": "طلای شما با موفقیت نقد شد",
            "sold_grams": round(amount, 2),
            "received_cash": received_cash
        }, status=status.HTTP_200_OK)


class BuyGoldView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        gold_price = 8000000

        amount = request.data.get("amount")
        cash_amount = request.data.get("cash_amount")

        if amount and cash_amount:
            return Response({"error": "فقط یکی از مقادیر گرم طلا یا مبلغ را وارد کنید"},
                            status=status.HTTP_400_BAD_REQUEST)

        if not amount and not cash_amount:
            return Response({"error": "یا مقدار طلا یا مبلغ پرداختی باید وارد شود."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            if amount:
                amount = float(amount)
                if amount <= 0:
                    raise ValueError
                cash_amount = amount * gold_price
            elif cash_amount:
                cash_amount = float(cash_amount)
                if cash_amount <= 0:
                    raise ValueError
                amount = round(cash_amount / gold_price, 2)
        except ValueError:
            return Response({"error": "مقدار وارد شده نامعتبر است."},
                            status=status.HTTP_400_BAD_REQUEST)

        gold_wallet = UserWallet.objects.get(user=user, wallet__name="gold")
        cash_wallet = UserWallet.objects.get(user=user, wallet__name="cash")

        if cash_wallet.amount < cash_amount:
            return Response({"error": "موجودی کیف پول نقدی شما کافی نیست."},
                            status=status.HTTP_400_BAD_REQUEST)
        else:
            cash_wallet.amount -= cash_amount
            cash_wallet.save()

            gold_wallet.amount += amount
            gold_wallet.save()

            Transaction.objects.create(
                user_wallet=gold_wallet,
                amount=amount,
                transaction_type="decremental",
                description=f"خرید {amount:.2f} گرم طلا"
            )

            return Response({
                "message": "خرید طلا با موفقیت انجام شد",
                "purchased_grams": round(amount, 2),
                "paid_cash": round(cash_amount)
            }, status=status.HTTP_200_OK)


class ChargeWalletView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        user = request.user
        amount = request.data.get("amount")

        try:
            user_wallet = UserWallet.objects.get(user=user, wallet__name="cash")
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


class AddressViewSet(viewsets.ModelViewSet):
    serializer_class = AddressSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwner]

    def get_queryset(self):
        return Address.objects.filter(user=self.request.user)

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class WalletBalanceView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        wallets = UserWallet.objects.filter(user=request.user)
        data = {}

        for w in wallets:
            if w.wallet.name == 'cash':
                data['cash'] = {
                    'amount': round(w.amount, 2)
                }
            else:
                data[w.wallet.name] = {
                    'amount': round(w.amount, 2),
                    'blocked_amount': round(w.blocked_amount, 2)
                }

        return Response(data)


class CancelOverdueLoansView(APIView):
    @transaction.atomic
    def post(self, request):
        now = timezone.now()
        overdue_date = now - timedelta(days=7)

        overdue_installments = Installment.objects.filter(
            status="unpaid",
            due_date__lte=overdue_date,
            loan__status="in_progress"
        )

        if not overdue_installments.exists():
            return Response({"detail": "No overdue installments found."}, status=status.HTTP_200_OK)

        processed_loans = set()

        for inst in overdue_installments:
            loan = inst.loan

            if loan.id in processed_loans:
                continue

            paid_installments = loan.installments.filter(status="paid")
            refund_amount = 0

            for p in paid_installments:
                refund_amount += p.amount_due
                if hasattr(p, "penalty"):
                    refund_amount += p.penalty.amount

            user = loan.user_wallet.user
            cash_wallet = UserWallet.objects.get(user=user, wallet__name="cash")
            cash_wallet.amount += refund_amount
            cash_wallet.save()

            loan.status = "cancelled"
            loan.cancelled_at = now
            loan.save()

            if loan.user_grade:
                loan.user_grade.status = "cancelled"
                loan.user_grade.save()

            total_due = loan.installments.aggregate(total=models.Sum('amount_due'))['total'] or 0
            penalty_amount = total_due * 0.10
            penalty, created = Penalty.objects.get_or_create(
                installment=inst,
                defaults={
                    "amount": penalty_amount,
                    "reason": "10% penalty for cancelled loan"
                }
            )

            if not created:
                penalty.amount += penalty_amount
                penalty.reason = "Updated with 10% penalty for cancelled loan"
                penalty.save()

            loan.installments.filter(status='unpaid').exclude(id=inst.id).delete()

            processed_loans.add(loan.id)

        return Response({"detail": "Overdue loans processed successfully."}, status=status.HTTP_200_OK)


class TicketView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TicketMessageSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user
        body = request.data.get("body")

        if 'title' not in data:
            return Response({"error": "لطفا موضوع تیکت را وارد کنید"}, status=status.HTTP_400_BAD_REQUEST)
        else:
            Ticket.objects.create(user=user, title=data['title'], body=body)

        return Response({"detail": "تیکت شما با موفقیت ثبت شد."}, status=201)


class MessageView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = TicketMessageSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = request.user

        ticket = data['ticket']

        TicketMessage.objects.create(
            ticket=ticket,
            sender=user,
            message=data['message']
        )

        return Response({"detail": "با موفقیت ثبت شد."}, status=201)


class TicketListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        tickets = Ticket.objects.prefetch_related('messages').filter(user=user)

        data = []
        for ticket in tickets:
            data.append({
                "id": ticket.id,
                "title": ticket.title,
                "body": ticket.body,
                "created_at": ticket.created_at,
                "messages": [
                    {
                        "id": message.id,
                        "message": message.message,
                        "sender": str(message.sender),
                        "send_at": message.send_at,
                    }
                    for message in ticket.messages.all()
                ]
            })

        return Response(data)

