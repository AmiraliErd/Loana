from rest_framework import serializers
from users.models import User, Profile
from finance.models import TicketMessage, Loan
from finance.models import UserWallet, Wallet, Ticket


class UserSerializer(serializers.ModelSerializer):
    gold_wallet = serializers.SerializerMethodField()
    silver_wallet = serializers.SerializerMethodField()
    cash_wallet = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            'id', 'phone_number', 'first_name', 'last_name', 'sheba', 'national_code', 'email', 'role', 'bank_name',
            'gold_wallet', 'silver_wallet', 'cash_wallet', 'good_customer'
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


class CreateUserSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    national_code = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    sheba = serializers.CharField()
    bank_name = serializers.CharField()
    email = serializers.EmailField(required=False, allow_blank=True)
    role = serializers.CharField(required=False, allow_blank=True)
    is_active = serializers.BooleanField(required=False, default=True)
    is_2fa = serializers.BooleanField(required=False, default=False)
    password = serializers.CharField(required=False, allow_blank=True, write_only=True)
    profile_img = serializers.SerializerMethodField()

    def create(self, validated_data):
        password = validated_data.pop("password", None)
        role_name = validated_data.pop("role", "user")

        user = User.objects.create_user(
            password=password,
            role_name=role_name,
            **validated_data
        )
        return user

    def validate_email(self, value):
        return value or None

    def validate_role(self, value):
        role_name = value.strip().lower() if value else "user"

        if role_name == "admin":
            raise serializers.ValidationError("امکان ساخت کاربر با نقش 'admin' وجود ندارد.")

        return role_name

    def get_profile_img(self, obj):
        try:
            profile = obj.profile
            if profile.profile_img:
                return profile.profile_img.url
        except Profile.DoesNotExist:
            pass

        default_path = "media/images/default.png"
        return default_path


class LoanListSerializer(serializers.ModelSerializer):
    user = serializers.SerializerMethodField()
    total_amount_due = serializers.SerializerMethodField()

    class Meta:
        model = Loan
        fields = ["id", "user", "amount", "total_amount_due", "created_at", "status"]

    def get_user(self, obj):
        full_name = f"{obj.user_wallet.user.first_name} {obj.user_wallet.user.last_name}"
        return full_name

    def get_total_amount_due(self, obj):
        return sum(installment.amount_due for installment in obj.installments.all())
