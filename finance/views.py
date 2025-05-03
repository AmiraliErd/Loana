from django.shortcuts import render
from django.utils import timezone
from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
import random
from finance.models import UserGrade, Loan, BankGrade
from finance.serializers import CreditRequestSerializer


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

        if grade_code.startswith('A'):
            amount = 10
        elif grade_code.startswith('B'):
            amount = 7.5
        elif grade_code.startswith('C'):
            amount = 6
        else:
            return Response({"detail": "گرید انتخاب شده نامعتبر است."}, status=status.HTTP_400_BAD_REQUEST)

        # به‌روزرسانی UserGrade
        user_grade.grade = selected_bank_grade
        user_grade.status = 'completed'
        user_grade.achieved_at = timezone.now()
        user_grade.save()

        # به‌روزرسانی Loan
        loan = Loan.objects.get(user_grade=user_grade)
        loan.amount = amount
        loan.save()

        return Response({
            "message": "اعتبارسنجی تا ۲۴ ساعت اعتبار دارد.",
            "grade": grade_code,
            "amount": amount,
            "achieved_at": user_grade.achieved_at
        })
