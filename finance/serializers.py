from django.utils import timezone
from jdatetime import timedelta
from rest_framework import serializers
from finance.models import UserGrade, Loan, Wallet, UserWallet, BankGrade


class CreditRequestSerializer(serializers.Serializer):
    def validate(self, attrs):
        user = self.context['request'].user

        if UserGrade.objects.filter(user=user, status='in_progress').exists():
            raise serializers.ValidationError("هنوز گرید شما تعیین نشده است")

        if Loan.objects.filter(user_grade__user=user, status='in_progress'):
            raise serializers.ValidationError("شما هم اکنون یک درخواست اعتبار در حال بررسی دارید.")

        return attrs

    def create(self, validated_data):
        user = self.context['request'].user

        user_grade = UserGrade.objects.create(user=user, status='in_progress')

        user_wallet = UserWallet.objects.get(user=user, wallet__name='gold')

        # ساخت Loan اولیه با مبلغ صفر و وضعیت in_progress
        loan = Loan.objects.create(
            user_wallet=user_wallet,
            user_grade=user_grade,
            amount=0,
            status='in_progress'
        )

        return {"message": "نتیجه اعتبار سنجی در پنل کاربری اعلام می‌شود",
                "created_at": loan.created_at}
