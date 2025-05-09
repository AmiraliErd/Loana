from django.utils import timezone
from jdatetime import timedelta
from datetime import date
from rest_framework import serializers
from finance.models import UserGrade, Loan, Wallet, UserWallet, BankGrade, Installment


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


class InstallmentSerializer(serializers.ModelSerializer):
    period = serializers.SerializerMethodField()
    due_date = serializers.SerializerMethodField()
    amount_due = serializers.SerializerMethodField()
    debt = serializers.SerializerMethodField()
    status = serializers.CharField()

    class Meta:
        model = Installment
        fields = [
            'id',
            'period',
            'due_date',
            'amount_due',
            'debt',
            'status',
        ]

    def get_period(self, obj):
        total = obj.loan.installments.count()
        number = obj.installment_number
        return f"{number-1} از {total-1} قسط "

    def get_due_date(self, obj):
        if obj.status == 'paid':
            return obj.paid_at.strftime("%Y/%m/%d") if obj.paid_at else None
        else:
            today = date.today()
            if obj.due_date.date() < today:
                delta_days = (today - obj.due_date.date()).days
                return f"{delta_days} روز از مهلت پرداخت گذشته"
            return obj.due_date.strftime("%Y/%m/%d") if obj.due_date else None

    def get_amount_due(self, obj):
        if obj.status == 'paid':
            return f"{obj.amount_due:,} تومان"
        else:
            penalty = obj.calculate_penalty()
            total_price = obj.amount_due + penalty
            if penalty > 0:
                return f"{obj.amount_due:,} + {penalty:,} (جریمه دیرکرد)"
            return f"{obj.amount_due:,} تومان"

    def get_debt(self, obj):
        if obj.status == 'paid':
            # برای اقساط پرداخت‌شده از مقدار ذخیره‌شده استفاده شود
            return f"{obj.debt_snapshot:,} تومان" if obj.debt_snapshot else None
        else:
            # برای اقساط پرداخت‌نشده بدهی لحظه‌ای محاسبه شود
            unpaid_installments = obj.loan.installments.filter(status='unpaid')
            total_price = sum(i.amount_due for i in unpaid_installments)
            total_penalty = sum(i.calculate_penalty() for i in unpaid_installments)
            return f"{total_price + total_penalty:,} تومان"
