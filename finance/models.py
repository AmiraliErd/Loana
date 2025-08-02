from django.db import models

from users.models import User
from django.utils import timezone

class AdminWallet(models.Model):
    spark_daric_gold = models.FloatField()
    spark_share = models.FloatField()
    daric_share = models.FloatField()
    updated_at = models.DateTimeField(auto_now=True)


class Bank(models.Model):
    bank_name = models.CharField(max_length=100)
    bank_img = models.ImageField(null=True, blank=True)
    is_active = models.BooleanField(default=True)


class Wallet(models.Model):
    name = models.CharField(max_length=128, choices=[
        ('cash', 'cash'),
        ('gold', 'gold'),
        ('silver', 'silver'),
    ])


class UserWallet(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE,)
    wallet = models.ForeignKey(Wallet, on_delete=models.CASCADE)
    amount = models.FloatField(default=0)
    blocked_amount = models.FloatField(default=0)


class BankGrade(models.Model):
    grade = models.CharField(
        max_length=2,
        choices=[
            ('A1', 'A1'),
            ('A2', 'A2'),
            ('A3', 'A3'),
            ('B1', 'B1'),
            ('B2', 'B2'),
            ('B3', 'B3'),
            ('C1', 'C1'),
            ('C2', 'C2'),
            ('C3', 'C3'),
        ]
    )

class UserGrade(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    grade = models.ForeignKey(BankGrade, on_delete=models.CASCADE, null=True, blank=True)
    good_customer_level = models.CharField(max_length=5, choices=[
        ("100%", "صددرصد خوش حساب"),
        ("75%", "هفتاد و پنج درصد خوش حساب"),
        ("50%", "پنجاه درصد خوش حساب"),
        ("0%", "غیر خوش حساب"),
    ], default="0%")
    max_amount = models.FloatField(default=0)
    achieved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    status = models.CharField(max_length=24, choices=[
        ("cancelled", "cancelled"),
        ("in_progress", "in_progress"),
        ("completed", "completed"),
    ], default="in_progress")
    is_accepted = models.BooleanField(default=False)


class Transaction(models.Model):
    user_wallet = models.ForeignKey(UserWallet, on_delete=models.CASCADE)
    amount = models.FloatField()
    type = models.CharField(max_length=24, null=True, blank=True, choices=[
        ('credit', 'credit'),
        ('installment', 'installment'),
        ("charge", "charge"),
    ])
    transaction_type = models.CharField(max_length=24, choices=[
        ('incremental', 'incremental'),
        ('decremental', 'decremental'),
    ])
    description = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=24, default="successful", choices=[
        ('successful', 'successful'),
        ('unsuccessful', 'unsuccessful'),
        ('unknown', 'unknown'),
    ])


class Loan(models.Model):
    user_wallet = models.ForeignKey(UserWallet, on_delete=models.CASCADE)
    user_grade = models.ForeignKey(UserGrade, on_delete=models.CASCADE, null=True, blank=True)
    amount = models.FloatField(default=0)
    status = models.CharField(max_length=24, choices=[
        ("cancelled", "cancelled"),
        ("in_progress", "in_progress"),
        ("completed", "completed"),
    ], default="in_progress")
    created_at = models.DateTimeField(auto_now_add=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)


class Installment(models.Model):
    loan = models.ForeignKey(Loan, on_delete=models.CASCADE, related_name="installments")
    installment_number = models.IntegerField()
    amount_due = models.FloatField()
    paid_amount = models.FloatField(default=0)
    due_date = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=24, choices=[
        ("paid", "paid"),
        ("unpaid", "unpaid"),
    ], default="unpaid")
    paid_bank = models.CharField(max_length=100, null=True, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    debt_snapshot = models.FloatField(null=True, blank=True)

    def calculate_penalty(self):
        if self.status == "paid" or not self.due_date:
            return 0.0

        today = timezone.now().date()
        delay_days = (today - self.due_date.date()).days

        if delay_days <= 0:
            return 0.0

        return round((self.amount_due / 3000) * delay_days, 2)

    def update_or_create_penalty(self):
        if self.status == "paid":
            if hasattr(self, "penalty"):
                return self.penalty
            return None

        penalty_amount = self.calculate_penalty()
        if penalty_amount == 0:
            return 0.0

        now = timezone.now()
        days_late = (now.date() - self.due_date.date()).days
        reason = f"{days_late} روز تأخیر"

        if hasattr(self, "penalty"):
            if self.penalty.amount == penalty_amount:
                return self.penalty
            else:
                self.penalty.amount = penalty_amount
                self.penalty.date = now
                self.penalty.reason = reason
                self.penalty.save()
        else:
            self.penalty = Penalty.objects.create(
                installment=self,
                amount=penalty_amount,
                date=now,
                reason=reason
            )

            if self.loan.user_wallet.user.good_customer:
                self.loan.user_wallet.user.good_customer = False
                self.loan.user_grade.good_customer_level = "0%"
                self.loan.user_wallet.user.save()
                self.loan.user_grade.save()

        return self.penalty

    def mark_as_paid(self):
        if self.status == 'paid':
            return "قبلاً پرداخت شده"

        unpaid_installments = self.loan.installments.filter(status='unpaid').exclude(id=self.id)

        total_price = 0
        total_penalty = 0

        for installment in unpaid_installments:
            penalty = installment.update_or_create_penalty()
            penalty_amount = penalty.amount if penalty else 0
            total_price += installment.amount_due
            total_penalty += penalty_amount

        self.debt_snapshot = total_price + total_penalty
        self.status = 'paid'
        self.paid_at = timezone.now()
        self.save()
        return "پرداخت با موفقیت انجام شد"


class Penalty(models.Model):
    installment = models.OneToOneField(Installment, on_delete=models.CASCADE, related_name="penalty")
    amount = models.FloatField()
    date = models.DateTimeField(auto_now_add=True)
    reason = models.TextField()
    status = models.CharField(max_length=24, choices=[
        ("paid", "paid"),
        ("unpaid", "unpaid"),
    ], default="unpaid")


class Address(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="addresses")
    province = models.CharField(max_length=39)
    city = models.CharField(max_length=39)
    number = models.IntegerField()
    vahed = models.CharField(max_length=20)
    postal_code = models.CharField(max_length=10)
    description = models.TextField(null=True, blank=True)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.city}, {self.province} - {self.postal_code}"


class Ticket(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="tickets")
    title = models.CharField(max_length=100)
    body = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return f"{self.user} - {self.title}"


class TicketMessage(models.Model):
    ticket = models.ForeignKey(Ticket, on_delete=models.CASCADE, related_name="messages")
    message = models.TextField(null=True, blank=True)
    sender = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_messages")
    send_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
