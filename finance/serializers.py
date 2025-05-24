from django.utils import timezone
from jdatetime import timedelta
from datetime import date
from rest_framework import serializers
from finance.models import UserGrade, Loan, Wallet, UserWallet, BankGrade, Installment, Transaction, Address, Ticket


class CreditRequestSerializer(serializers.Serializer):
    def validate(self, attrs):
        user = self.context['request'].user
        now = timezone.now()
        thirty_days_ago = now - timedelta(days=30)

        if UserGrade.objects.filter(user=user, status='in_progress').exists():
            raise serializers.ValidationError("هنوز گرید شما تعیین نشده است")

        if Loan.objects.filter(user_grade__user=user, status='in_progress'):
            raise serializers.ValidationError("شما هم اکنون یک درخواست اعتبار در حال بررسی دارید.")

        recent_grades = UserGrade.objects.filter(user=user, created_at__gte=thirty_days_ago)

        if recent_grades.exists():
            request_count = recent_grades.count()
            wallet = UserWallet.objects.get(user=user, wallet__name="cash")
            paid_count = Transaction.objects.filter(
                user_wallet=wallet,
                amount=50000,
                type='credit',
                transaction_type='decremental',
                created_at__gte=thirty_days_ago
            ).count()

            # چون اولین درخواست رایگانه، فقط اگه تعداد درخواست‌ها > 1 باشه باید بررسی کنیم
            if request_count >= 1 and (request_count - 1) >= paid_count:
                raise serializers.ValidationError(
                    "برای انجام درخواست اعتبار جدید باید مبلغ 50,000 تومان واریز کنید")

        return attrs

    def create(self, validated_data):
        user = self.context['request'].user

        user_grade = UserGrade.objects.create(user=user, status='in_progress')

        return {"message": "نتیجه اعتبار سنجی در پنل کاربری اعلام می‌شود",
                "created_at": user_grade.created_at}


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
        penalty = obj.update_or_create_penalty()
        penalty_amount = penalty.amount if penalty else 0

        print(penalty_amount)
        total = obj.amount_due + penalty_amount
        if penalty_amount > 0:
            return f"{obj.amount_due:,} + {penalty_amount:,} (جریمه دیرکرد)"
        return f"{total:,} تومان"

    def get_debt(self, obj):
        if obj.status == 'paid':
            return f"{obj.debt_snapshot:,} تومان" if obj.debt_snapshot else None

        unpaid_installments = obj.loan.installments.filter(status='unpaid')

        total_due = 0
        total_penalty = 0

        for installment in unpaid_installments:
            penalty = installment.update_or_create_penalty()
            penalty_amount = penalty.amount if penalty else 0
            total_due += installment.amount_due
            total_penalty += penalty_amount

        return f"{total_due + total_penalty:,} تومان"


class UserGradeSerializer(serializers.ModelSerializer):
    grade = serializers.SerializerMethodField()

    class Meta:
        model = UserGrade
        exclude = ("user",)

    def get_grade(self, obj):
        if obj.grade:
            return obj.grade.grade
        return None


class TransactionSerializer(serializers.ModelSerializer):
    user_wallet = serializers.CharField(source="user_wallet.wallet.name")

    class Meta:
        model = Transaction
        fields = "__all__"


class AddressSerializer(serializers.ModelSerializer):
    class Meta:
        model = Address
        fields = [
            'id', 'province', 'city', 'number', 'vahed', 'postal_code',
            'latitude', 'longitude'
        ]


class TicketSerializer(serializers.ModelSerializer):
    replies = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Ticket
        fields = ['id', 'user', 'title', 'message', 'parent', 'sender', 'created_at', 'replies']
        read_only_fields = ['sender', 'replies', 'user']
        extra_kwargs = {
            'title': {'required': False},
            'parent': {'required': False},
        }

    def get_replies(self, obj):
        if obj.parent is None:
            return TicketSerializer(obj.children.all(), many=True).data
        return None

    def validate(self, data):
        user = self.context['request'].user
        parent = data.get('parent')
        title = data.get('title')
        message = data.get('message')

        if parent:
            if user.role.name not in ['admin', 'support']:
                raise serializers.ValidationError("فقط ادمین یا پشتیبانی می‌تونن پاسخ بدن.")

            if not message:
                raise serializers.ValidationError({"message": "ارسال پیام الزامی است."})

            if title:
                raise serializers.ValidationError({"title": "ارسال عنوان برای پاسخ مجاز نیست."})

        else:
            if not title:
                raise serializers.ValidationError({"title": "موضوع الزامی است."})
            if not message:
                raise serializers.ValidationError({"message": "ارسال پیام الزامی است."})
            if 'parent' in self.initial_data:
                raise serializers.ValidationError({"parent": "ارسال parent برای تیکت جدید مجاز نیست."})

        return data

    def create(self, validated_data):
        user = self.context['request'].user
        parent = validated_data.get('parent')

        if parent:
            validated_data['title'] = parent.title
            validated_data['user'] = parent.user
        else:
            validated_data['user'] = user

        validated_data['sender'] = user
        return super().create(validated_data)
