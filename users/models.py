from django.db import models
import uuid
from django.utils import timezone
from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin


from users.managers import UserManager
class Role(models.Model):
    name = models.CharField(max_length=32, null=False, blank=False, unique=True, choices=[('admin', 'admin'), ('user', 'user'), ('support', 'support')])

    def __str__(self):
        return self.name


class User(AbstractBaseUser, PermissionsMixin):
    uuid = models.UUIDField(editable=False, unique=True, null=False, blank=False, default=uuid.uuid4())
    phone_number = models.CharField(max_length=11, null=False, blank=False, db_index=True, unique=True, )
    password = models.CharField(null=True, blank=True, max_length=255)
    sheba = models.CharField(max_length=26, null=False, blank=False) #? TODO: must check with Iran's bank system validation for the sheba code of credit cards.
    national_code = models.CharField(max_length=10, null=False, blank=False, unique=True, db_index=True)
    is_active = models.BooleanField(default=False)
    email = models.EmailField(unique=True, null=True, blank=True)
    first_name = models.CharField(max_length=32, null=False, blank=False)
    last_name = models.CharField(max_length=32, null=False, blank=False)
    role = models.ForeignKey("Role", on_delete=models.CASCADE, null=False, blank=False)
    is_2fa = models.BooleanField(default=False)
    good_customer = models.BooleanField(default=False)
    bank_name = models.CharField(null=True, blank=True, max_length=64)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)

    USERNAME_FIELD = 'phone_number'

    REQUIRED_FIELDS = ['national_code']

    objects = UserManager()

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.phone_number}"


class OTP(models.Model):
    phone_number=models.CharField(max_length=11)
    otp_code=models.CharField(max_length=8)
    otp_expire=models.DateTimeField(null=False,blank=False)
    max_try=models.IntegerField(default=3,max_length=2)
    otp_for=models.CharField(max_length=50,default="login")
    class Meta:
        verbose_name = 'otp'
        verbose_name_plural = 'otps'
        db_table = 'otp'


class Profile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile")
    profile_img = models.ImageField(upload_to='uploads/profile_img', null=True, blank=True, default="uploads/images/default.png")

