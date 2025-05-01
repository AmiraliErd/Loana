from rest_framework import serializers
from django.utils import timezone
from users.models import User, OTP, Profile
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
    otp_for = serializers.CharField(default="Register")

    def validate(self, attrs):
        phone_number = attrs.get('phone_number')
        otp_code = attrs.get('otp_code')
        otp_for = attrs.get('otp_for')

        try:
            otp = OTP.objects.get(phone_number=phone_number, otp_code=otp_code, otp_for=otp_for)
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


class SetEmailAndPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)
    confirm_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs['password'] != attrs['confirm_password']:
            raise serializers.ValidationError("رمز عبور و تکرار آن یکسان نیستند.")
        return attrs



class UserProfileSerializer(serializers.ModelSerializer):
    profile_img = serializers.SerializerMethodField()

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
            "profile_img"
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
