from rest_framework import serializers
from django.utils import timezone
from users.models import User, OTP, Profile
from finance.models import Loan, UserGrade
from rest_framework_simplejwt.tokens import RefreshToken
import os


class UserRegisterSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    national_code = serializers.CharField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    sheba = serializers.CharField()
    bank_name = serializers.CharField()
    otp_code = serializers.CharField()

    def validate(self, attrs):
        phone_number = attrs.get('phone_number')
        otp_code = attrs.get('otp_code')

        try:
            otp = OTP.objects.get(phone_number=phone_number, otp_code=otp_code, otp_for="register")
        except OTP.DoesNotExist:
            raise serializers.ValidationError("کد وارد شده معتبر نیست")

        if otp.otp_expire < timezone.now():
            raise serializers.ValidationError("کد منقضی شده است")

        if User.objects.filter(phone_number=phone_number).exists():
            raise serializers.ValidationError("کاربری با این شماره قبلاً ثبت‌نام کرده است")

        return attrs

    def create(self, validated_data):
        user = User.objects.create_user(
            phone_number=validated_data['phone_number'],
            national_code=validated_data['national_code'],
            first_name=validated_data['first_name'],
            last_name=validated_data['last_name'],
            sheba=validated_data['sheba'],
            bank_name=validated_data['bank_name'],
        )
        user.is_active = True
        user.save()

        refresh = RefreshToken.for_user(user)
        return {
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }


class LoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField()
    otp_code = serializers.CharField()

    def validate(self, attrs):
        phone_number = attrs.get("phone_number")
        otp_code = attrs.get("otp_code")

        try:
            otp = OTP.objects.get(phone_number=phone_number, otp_code=otp_code, otp_for="login")
        except OTP.DoesNotExist:
            raise serializers.ValidationError("کد وارد شده معتبر نیست یا برای لاگین صادر نشده است")

        if otp.otp_expire < timezone.now():
            raise serializers.ValidationError("کد منقضی شده است")

        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            raise serializers.ValidationError("کاربری با این شماره ثبت‌نام نکرده است")

        # بررسی ورود دو مرحله‌ای
        if user.is_2fa:
            return {
                "is_2fa": True,
                "message": "رمز عبور را وارد کنید",
            }

        else:
            refresh = RefreshToken.for_user(user)
            return {
                "is_2fa": False,
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                }
            }


class EmailOtpSerializer(serializers.Serializer):
    email = serializers.EmailField()


class SetEmailPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField()
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError("رمز عبور و تکرار آن یکسان نیستند.")

        # ایمیل نباید قبلاً استفاده شده باشد
        if User.objects.filter(email=attrs['email']).exists():
            raise serializers.ValidationError("این ایمیل قبلاً استفاده شده است.")
        return attrs

    def validate_otp_code(self, code):
        user = self.context['request'].user
        try:
            otp = OTP.objects.get(
                phone_number=user.phone_number,
                otp_code=code,
                otp_for="set_email"
            )
        except OTP.DoesNotExist:
            raise serializers.ValidationError("کد تأیید نامعتبر است.")

        if otp.otp_expire < timezone.now():
            raise serializers.ValidationError("کد منقضی شده است.")
        return code


class ChangePasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    otp_code = serializers.CharField()
    current_password = serializers.CharField(write_only=True, required=False)
    new_password = serializers.CharField(write_only=True)
    confirm_new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = self.context['request'].user

        if attrs['email'] != user.email:
            raise serializers.ValidationError("ایمیل وارد شده با ایمیل حساب شما مطابقت ندارد.")

        current_password = attrs.get('current_password')

        if current_password:
            if not user.check_password(current_password):
                raise serializers.ValidationError("رمز عبور فعلی نادرست است.")
        else:
            if user.is_2fa == True:
                if user.check_password(attrs['new_password']):
                    raise serializers.ValidationError("رمز عبور جدید باید با رمز قبلی متفاوت باشد.")
            else:
                raise serializers.ValidationError("هنوز برای شما ایمیل و پسوردی ست نشده است")


        if attrs['new_password'] != attrs['confirm_new_password']:
            raise serializers.ValidationError("رمز عبور جدید و تکرار آن مطابقت ندارند.")

        try:
            otp = OTP.objects.get(
                phone_number=user.phone_number,
                otp_code=attrs['otp_code'],
                otp_for="set_email"
            )
        except OTP.DoesNotExist:
            raise serializers.ValidationError("کد تأیید نامعتبر است.")

        if otp.otp_expire < timezone.now():
            raise serializers.ValidationError("کد تأیید منقضی شده است.")

        return attrs


class UserProfileSerializer(serializers.ModelSerializer):
    profile_img = serializers.SerializerMethodField()
    pending_loan = serializers.SerializerMethodField()
    grade = serializers.SerializerMethodField()
    grade_achieved_date = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id",
            "phone_number",
            "sheba",
            "national_code",
            "is_active",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_2fa",
            "bank_name",
            "profile_img",
            "pending_loan",
            "grade",
            "grade_achieved_date"
        ]

    def get_profile_img(self, obj):
        request = self.context.get("request")
        try:
            profile = obj.profile
            if profile.profile_img:
                return request.build_absolute_uri(profile.profile_img.url)
        except Profile.DoesNotExist:
            pass

        default_path = "media/images/default.png"
        return request.build_absolute_uri(f"/{default_path}")

    def get_pending_loan(self, obj):
        if Loan.objects.filter(user_grade__user=obj, status='in_progress').exists():
            in_progress_loan = Loan.objects.filter(user_grade__user=obj, status='in_progress').last()
            return in_progress_loan.created_at
        else:
            return None

    def get_grade(self, obj):
        if UserGrade.objects.filter(user=obj, status='completed').exists():
            user_grade = UserGrade.objects.filter(user=obj, status='completed').last()
            return user_grade.grade.grade
        else:
            return None

    def get_grade_achieved_date(self, obj):
        if UserGrade.objects.filter(user=obj, status='completed').exists():
            user_grade = UserGrade.objects.filter(user=obj, status='completed').last()
            return user_grade.achieved_at
        else:
            return None
