from django.shortcuts import render
from rest_framework.views import APIView
import random
import string
import re
from rest_framework.response import Response
from rest_framework import status
import datetime
from django.utils import timezone
from users.models import OTP
import requests
from rest_framework.response import Response
# Create your views here.



class SendOTP(APIView):
    def generate_otp(self):
        return ''.join(random.choices(string.digits, k=8))

    def validate_phone_number(self, phone_number: str):
        pattern = r"^0(9[0-9]{1}[0-9]{1})\d{7}$"
        return bool(re.match(pattern, phone_number))

    def post(self, request):
        if request.data.get("phone_number") is None:
            return Response({"error": "send phone_number"}, status=status.HTTP_400_BAD_REQUEST)
        phone_number = request.data["phone_number"]
        if not self.validate_phone_number(phone_number):
            return Response({"error": "phone number format is not valid"}, status=status.HTTP_400_BAD_REQUEST)
        code = self.generate_otp()
        if OTP.objects.filter(phone_number=phone_number, otp_for="login").exists():
            otp = OTP.objects.get(phone_number=phone_number, otp_for="login")
            num_try = ((timezone.now() - otp.otp_expire - datetime.timedelta(minutes=2)) / datetime.timedelta(
                minutes=20))
            if int(num_try) > 0:
                all_try = int(num_try) + otp.max_try
            else:
                all_try = otp.max_try
            if all_try <= 0:
                return Response({"error": "request limit,try 20 minute later"}, status=status.HTTP_400_BAD_REQUEST)
            elif all_try >= 3:
                otp.otp_code = code
                otp.max_try = 2
                otp.otp_expire = timezone.now() + datetime.timedelta(minutes=2)
                otp.save()
            else:
                otp.otp_code = code
                otp.max_try = all_try - 1
                otp.otp_expire = timezone.now() + datetime.timedelta(minutes=2)
                otp.save()
        else:
            OTP.objects.create(phone_number=phone_number, otp_for="login", otp_code=code,
                               otp_expire=timezone.now() + datetime.timedelta(minutes=2), max_try=2)

        ## SMS HANDLING
        print(code)
        data = {'from': '50002710054854', 'to': request.data["phone_number"],
                'text': f'کدِ ورود شما به ایوام \n {code}'}
        response = requests.post('https://console.melipayamak.com/api/send/simple/2d475adf0f3f4fa3bf59f1a99eed0712',
                                 json=data)
        if response.json()["status"] == "ارسال موفق بود":
            return Response({"message": "با موفقیت ارسال شد"}, status=status.HTTP_200_OK)
        else:
            return Response({"message": "ارسال کد با خطایی مواجه شد."}, status=status.HTTP_400_BAD_REQUEST)