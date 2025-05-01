from django.shortcuts import render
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
from users.serializers import UserRegisterSerializer, SetEmailAndPasswordSerializer, UserProfileSerializer


class SendOTPView(APIView):
    def generate_otp(self):
        return ''.join(random.choices(string.digits, k=8))

    def validate_phone_number(self, phone_number: str):
        pattern = r"^0(9[0-9]{1}[0-9]{1})\d{7}$"
        return bool(re.match(pattern, phone_number))

    def post(self, request):
        phone_number = request.data.get("phone_number")
        otp_for = request.data.get("otp_for", "login")  # مقدار پیش‌فرض

        if not phone_number:
            return Response({"error": "send phone_number"}, status=status.HTTP_400_BAD_REQUEST)
        if not self.validate_phone_number(phone_number):
            return Response({"error": "phone number format is not valid"}, status=status.HTTP_400_BAD_REQUEST)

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

        ## SMS HANDLING
        print(code)
        data = {'from': '50002710054854', 'to': request.data["phone_number"],
                'text': f'کدِ ورود شما به لونا \n {code}'}
        response = requests.post('https://console.melipayamak.com/api/send/simple/2d475adf0f3f4fa3bf59f1a99eed0712',
                                 json=data)
        if response.json()["status"] == "ارسال موفق بود":
            return Response({"message": "با موفقیت ارسال شد",
                             "otp_code": code  # برای تست فرانت
                             }, status=status.HTTP_200_OK)
        else:
            return Response({"message": "ارسال کد با خطایی مواجه شد.",
                             "otp_code": code}, status=status.HTTP_400_BAD_REQUEST)


class UserRegisterView(APIView):
    def post(self, request):
        serializer = UserRegisterSerializer(data=request.data)
        if serializer.is_valid():
            tokens = serializer.save()
            return Response(tokens, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class SetEmailAndPasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = SetEmailAndPasswordSerializer(data=request.data)
        if serializer.is_valid():
            user = request.user
            email = serializer.validated_data['email']
            password = serializer.validated_data['password']

            # ایمیل تکراری نباشه
            if User.objects.filter(email=email).exclude(pk=user.pk).exists():
                return Response({"detail": "این ایمیل قبلاً استفاده شده است."}, status=status.HTTP_400_BAD_REQUEST)

            user.email = email
            user.set_password(password)
            user.is_2fa = True
            user.save()

            return Response({"detail": "ایمیل و رمز عبور با موفقیت ست شدند."}, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class UserProfileView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user, context={"request": request})
        return Response(serializer.data)
