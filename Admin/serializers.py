from rest_framework import serializers
from users.models import User
from finance.models import TicketMessage
from finance.models import UserWallet, Wallet, Ticket


class UserSerializer(serializers.ModelSerializer):
    gold_wallet = serializers.SerializerMethodField()
    silver_wallet = serializers.SerializerMethodField()
    cash_wallet = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'phone_number', 'first_name', 'last_name', 'sheba', 'national_code', 'email', 'role', 'bank_name',
            'gold_wallet', 'silver_wallet', 'cash_wallet',
        ]

    def get_gold_wallet(self, obj):
        wallet = Wallet.objects.get(name="gold")
        userwallet = UserWallet.objects.get(user=obj, wallet=wallet)
        return userwallet.amount if userwallet else 0

    def get_cash_wallet(self, obj):
        wallet = Wallet.objects.get(name="cash")
        userwallet = UserWallet.objects.get(user=obj, wallet=wallet)
        return userwallet.amount if userwallet else 0

    def get_silver_wallet(self, obj):
        wallet = Wallet.objects.get(name="silver")
        userwallet = UserWallet.objects.get(user=obj, wallet=wallet)
        return userwallet.amount if userwallet else 0


class MessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = TicketMessage
        fields = "__all__"


class TicketSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True)
    class Meta:
        model = Ticket
        fields = "__all__"
        

class InstallmentListSerializer(serializers.Serializer):
    full_name = serializers.CharField()
    paid_count = serializers.IntegerField()
    unpaid_count = serializers.IntegerField()
    amount_due = serializers.FloatField()
    due_date = serializers.DateField()
    penalty = serializers.CharField()
