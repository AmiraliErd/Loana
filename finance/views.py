from django.shortcuts import render
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
import random
from datetime import timedelta
from dateutil.relativedelta import relativedelta
from finance.models import UserGrade, UserWallet, Loan, BankGrade, Installment, Transaction, Penalty
from finance.serializers import CreditRequestSerializer, InstallmentSerializer
from django.core.exceptions import ObjectDoesNotExist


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
        user_grade.save()

        return Response({
            "message": "اعتبارسنجی تا ۲۴ ساعت اعتبار دارد.",
            "grade": grade_code,
            "achieved_at": user_grade.achieved_at
        })


class SelectCreditAmountView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        amount = request.data.get("amount")

        try:
            amount = float(amount)
            if amount <= 0:
                raise ValueError
        except (TypeError, ValueError):
            return Response({"detail": "مقدار اعتبار باید یک عدد مثبت باشد."}, status=status.HTTP_400_BAD_REQUEST)

        user = request.user

        user_grade = UserGrade.objects.filter(user=user, status='completed').order_by('-achieved_at').first()

        if not user_grade:
            return Response({"detail": "گرید اعتباری معتبری یافت نشد."}, status=status.HTTP_400_BAD_REQUEST)

        grade_code = user_grade.grade.grade

        if grade_code.startswith('A'):
            max_amount = 10
        elif grade_code.startswith('B'):
            max_amount = 7.5
        elif grade_code.startswith('C'):
            max_amount = 5
        else:
            return Response({"detail": "گرید کاربر نامعتبر است."}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

        if amount > max_amount:
            return Response({
                "detail": f"سقف اعتبار برای گرید شما {max_amount} گرم طلا است."
            }, status=status.HTTP_400_BAD_REQUEST)

        user_wallet = UserWallet.objects.get(user=user, wallet__name='gold')

        Loan.objects.create(
            user_wallet=user_wallet,
            user_grade=user_grade,
            amount=amount,
            status='in_progress'
        )
        return Response({
            "message": "میزان اعتبار با موفقیت ثبت شد.",
            "amount": amount,
            "max_amount": max_amount
        })


class CreateInstallmentsView(APIView):
    def post(self, request):
        user = request.user
        num_installments = int(request.data.get("installments", 0))

        if not 1 <= num_installments <= 6:
            return Response({"detail": "لطفا تعداد اقساط را بین 1 تا 6 ماه انتخاب کنید"}, status=status.HTTP_400_BAD_REQUEST)

        user_grade = UserGrade.objects.filter(user=user, status="completed").order_by('-achieved_at').first()
        if not user_grade:
            return Response({"detail": "شما هنوز گریدی دریافت نکرده اید"}, status=status.HTTP_400_BAD_REQUEST)

        loan = Loan.objects.filter(user_grade=user_grade, status="in_progress").order_by('-created_at').first()
        if not loan:
            return Response({"detail": "شما اعتبار سنجی تایید شده ای ندارید"}, status=status.HTTP_400_BAD_REQUEST)

        # محاسبه مبلغ هر قسط
        amount = float(loan.amount)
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

        return Response({"detail": "Installments created successfully."}, status=status.HTTP_201_CREATED)


class UserInstallmentsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        status_filter = request.query_params.get('status')  # can be 'paid' or 'unpaid'
        user = request.user

        installments = Installment.objects.filter(loan__user_grade__user=user)

        if status_filter == 'unpaid':
            # فقط اولین قسط باز از وام رو می‌گیریم
            installment = installments.filter(status='unpaid').order_by('installment_number').first()
            serializer = InstallmentSerializer(installment)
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
            wallet = UserWallet.objects.get(user=user, wallet__name="cash")
        except UserWallet.DoesNotExist:
            return Response({"error": "کیف پول یافت نشد"}, status=status.HTTP_404_NOT_FOUND)

        if type == "credit":
            Transaction.objects.create(
                user_wallet=wallet,
                amount=50000,
                type="credit",
                transaction_type="decremental",
                description="پرداخت تستی برای درخواست اعتبار"
            )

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

            installment.mark_as_paid()

            Transaction.objects.create(
                user_wallet=wallet,
                amount=total_due,
                type="installment",
                transaction_type="decremental",
                description=f"پرداخت قسط شماره {installment.installment_number} از وام {installment.loan.id}"
            )

            return Response({"message": "پرداخت قسط با موفقیت انجام شد."})

        else:
            return Response({"error": "نوع پرداخت نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)

