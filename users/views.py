from django.shortcuts import render
from jdatetime import timedelta
from rest_framework.views import APIView
import random
import string
import re
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework import status
import datetime
from django.utils import timezone
from users.models import OTP, User
import requests
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from users.serializers import UserRegisterSerializer, UserProfileSerializer, \
    LoginSerializer, EmailOtpSerializer, SetEmailPasswordSerializer, ChangePasswordSerializer


class SendOTPView(APIView):
    def generate_otp(self):
        # return ''.join(random.choices(string.digits, k=8))
        return '22572090'

    def validate_phone_number(self, phone_number: str):
        pattern = r"^0(9[0-9]{1}[0-9]{1})\d{7}$"
        return bool(re.match(pattern, phone_number))

    def post(self, request):
        phone_number = request.data.get("phone_number")

        if not phone_number:
            return Response({"error": "send phone_number"}, status=status.HTTP_400_BAD_REQUEST)
        if not self.validate_phone_number(phone_number):
            return Response({"error": "phone number format is not valid"}, status=status.HTTP_400_BAD_REQUEST)

        # بررسی وجود کاربر و تعیین otp_for
        otp_for = "login" if User.objects.filter(phone_number=phone_number).exists() else "register"

        code = self.generate_otp()

        try:
            otp = OTP.objects.get(phone_number=phone_number, otp_for=otp_for)
            num_try = ((timezone.now() - otp.otp_expire - datetime.timedelta(minutes=2)) / datetime.timedelta(minutes=20))
            all_try = int(num_try) + otp.max_try if int(num_try) > 0 else otp.max_try

            if all_try <= 0:
                return Response({"error": "request limit, try 20 minutes later"}, status=status.HTTP_400_BAD_REQUEST)

            otp.otp_code = code
            otp.max_try = 2 if all_try >= 3 else all_try - 1
            otp.otp_expire = timezone.now() + datetime.timedelta(minutes=2)
            otp.save()
        except OTP.DoesNotExist:
            OTP.objects.create(
                phone_number=phone_number,
                otp_for=otp_for,
                otp_code=code,
                otp_expire=timezone.now() + datetime.timedelta(minutes=2),
                max_try=2
            )

        # ارسال پیامک (برای تست کد در فرانت هم فرستاده می‌شود)
        print(code)
        data = {
            'from': '50002710054854',
            'to': phone_number,
            'text': f'کدِ {"ورود" if otp_for == "login" else "ثبت‌نام"} شما به لونا \n {code}'
        }
        response = requests.post(
            'https://console.melipayamak.com/api/send/simple/2d475adf0f3f4fa3bf59f1a99eed0712',
            json=data
        )
        print(response)

        if response.json().get("status") == "ارسال موفق بود":
            return Response({
                "message": "با موفقیت ارسال شد",
                "otp_code": code,  # برای تست
                "otp_for": otp_for,
                "code_expires_at": timezone.now() + datetime.timedelta(minutes=2)
            }, status=status.HTTP_200_OK)
        else:
            return Response({
                "message": "ارسال کد با خطایی مواجه شد.",
                "otp_code": code,
                "otp_for": otp_for,
                "code_expires_at": timezone.now() + datetime.timedelta(minutes=2)
            }, status=status.HTTP_200_OK)


class UserRegisterView(APIView):
    def post(self, request):
        serializer = UserRegisterSerializer(data=request.data)
        if serializer.is_valid():
            tokens = serializer.save()
            return Response(tokens, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class LoginCheckOtp(APIView):
    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        if serializer.is_valid():
            data = serializer.validated_data
            if data.get("is_2fa"):
                return Response(data, status=status.HTTP_206_PARTIAL_CONTENT)
            return Response(data["tokens"], status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)



class PasswordLoginView(APIView):
    def post(self, request):
        phone_number = request.data.get("phone_number")
        password = request.data.get("password")

        if not phone_number or not password:
            return Response({"detail": "شماره تلفن و رمز عبور الزامی است."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            return Response({"detail": "کاربری با این شماره وجود ندارد."}, status=status.HTTP_404_NOT_FOUND)

        if not user.is_2fa:
            return Response({"detail": "این کاربر احراز هویت دو مرحله‌ای ندارد."}, status=status.HTTP_400_BAD_REQUEST)

        if not user.check_password(password):
            return Response({"detail": "رمز عبور اشتباه است."}, status=status.HTTP_401_UNAUTHORIZED)

        refresh = RefreshToken.for_user(user)
        return Response({
            "access": str(refresh.access_token),
            "refresh": str(refresh),
        }, status=status.HTTP_200_OK)


class SendEmailOtpView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = EmailOtpSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            email = serializer.validated_data['email']

            otp_code = str(random.randint(100000, 999999))
            otp_expire = timezone.now() + timedelta(minutes=5)

            OTP.objects.create(
                phone_number=user.phone_number,
                otp_code=otp_code,
                otp_expire=otp_expire,
                otp_for="set_email"
            )

            # ارسال ایمیل واقعی در صورت نیاز
            # send_email_otp(email, otp_code)

            return Response({"detail": "کد تأیید ارسال شد.",
                             "otp_code": otp_code,
                             "code_expires_at": otp_expire}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SendForgetPassOtpView(APIView):
    def post(self, request):
        serializer = EmailOtpSerializer(data=request.data)
        if serializer.is_valid():
            email = serializer.validated_data['email']
            user = User.objects.get(email=email, is_2fa=True)

            otp_code = str(random.randint(100000, 999999))
            otp_expire = timezone.now() + timedelta(minutes=5)

            OTP.objects.create(
                phone_number=user.phone_number,
                otp_code=otp_code,
                otp_expire=otp_expire,
                otp_for="forgot_password"
            )

            # ارسال ایمیل واقعی در مراحل نهایی
            # send_email_otp(email, otp_code)

            return Response({"detail": "کد تأیید ارسال شد.",
                             "otp_code": otp_code,
                             "otp_for": "forgot_password",
                             "code_expires_at": otp_expire}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class CheckForgetPassOtpView(APIView):
    def post(self, request):
        email = request.data.get('email')
        otp_code = request.data.get('otp_code')
        password = request.data.get('password')
        confirm_password = request.data.get('confirm_password')

        if not email or not otp_code:
            return Response({"detail": "ایمیل و کد تأیید الزامی هستند."},
                            status=status.HTTP_400_BAD_REQUEST)

        if not password or not confirm_password:
            return Response({"detail": "رمز عبور و تکرار آن الزامی هستند."},
                            status=status.HTTP_400_BAD_REQUEST)

        if password != confirm_password:
            return Response({"detail": "رمز عبور و تکرار آن مطابقت ندارند."},
                            status=status.HTTP_400_BAD_REQUEST)

        try:
            user = User.objects.get(email=email, is_2fa=True)
        except User.DoesNotExist:
            return Response({"detail": "کاربری با این ایمیل وجود ندارد."}, status=status.HTTP_404_NOT_FOUND)

        try:
            otp = OTP.objects.get(
                phone_number=user.phone_number,
                otp_code=otp_code,
                otp_for="forgot_password"
            )
        except OTP.DoesNotExist:
            return Response({"detail": "کد تأیید اشتباه است."}, status=status.HTTP_400_BAD_REQUEST)

        if otp.otp_expire < timezone.now():
            return Response({"detail": "کد تأیید منقضی شده است."}, status=status.HTTP_400_BAD_REQUEST)

        user.set_password(password)
        user.save()

        return Response({"detail": "رمز عبور با موفقیت تغییر یافت."}, status=status.HTTP_200_OK)


class SetEmailPasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SetEmailPasswordSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = request.user
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']

            user.email = email
            user.set_password(password)
            user.is_2fa = True
            user.save()

            return Response({"detail": "ایمیل و رمز عبور با موفقیت ثبت شدند."}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ChangePasswordSerializer(data=request.data, context={'request': request})
        if serializer.is_valid():
            user = request.user
            new_password = serializer.validated_data['new_password']

            user.set_password(new_password)
            user.save()

            return Response({"detail": "رمز عبور با موفقیت تغییر یافت."}, status=status.HTTP_200_OK)

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user, context={"request": request})
        return Response(serializer.data)


class LogoutView(APIView):
    def post(self, request):
        try:
            refresh_token = request.data["refresh_token"]
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(status=status.HTTP_205_RESET_CONTENT)
        except Exception as e:
            return Response({"error": str(e)}, status=status.HTTP_400_BAD_REQUEST)
