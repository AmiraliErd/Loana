from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
import uuid

from utils.value_objects import PhoneNumber, NationalID


class UserManager(BaseUserManager):
    def create_user(
            self,
            phone_number,
            national_code,
            first_name,
            last_name,
            is_active,
            is_2fa,
            sheba,
            bank_name,
            email=None,
            password=None,
            role_name='user',
    ):
        if not phone_number:
            raise ValueError("شماره تلفن اجباری است")

        if not national_code:
            raise ValueError("کدملی کاربر اجباری است")

        if not first_name or first_name == '':
            raise ValueError("نام کوچک مطابق با کدملی الزامی است")

        if not last_name or last_name == '':
            raise ValueError("نام خانوادگی مطابق با کدملی الزامی است")

        if not bank_name or bank_name == '':
            raise ValueError("نام بانک الزامی است")

        if not sheba or sheba == '':
            raise ValueError("شماره شبا الزامی است")

        validate_phone_number = PhoneNumber(phone_number)
        validate_national_code = NationalID(national_code)

        from django.apps import apps
        role_model = apps.get_model('users', 'Role')
        role = role_model.objects.get_or_create(name=role_name)

        user = self.model(
            uuid=uuid.uuid4(),
            first_name=first_name,
            last_name=last_name,
            phone_number=validate_phone_number.value,
            national_code=validate_national_code.value,
            email=email,
            is_active=is_active,
            is_2fa=is_2fa,
            role=role[0],
            sheba=sheba,
            bank_name=bank_name,
        )

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, national_code, password=None):
        validate_phone_number = PhoneNumber(phone_number)
        validate_national_code = NationalID(national_code)

        from django.apps import apps
        role_model = apps.get_model('users', 'Role')
        role = role_model.objects.get_or_create(name='admin')

        user = self.model(
            uuid=uuid.uuid4(),
            phone_number=validate_phone_number.value,
            national_code=validate_national_code.value,
            role=role[0]
        )

        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()

        user.is_active = True
        user.is_staff = True
        user.is_superuser = True
        user.save(using=self._db)
        return user
