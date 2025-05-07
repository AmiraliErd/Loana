from django_cron import CronJobBase, Schedule
from datetime import timedelta
from django.utils import timezone
from finance.models import Loan

class CancelExpiredLoansJob(CronJobBase):
    RUN_EVERY_MINS = 15

    schedule = Schedule(run_every_mins=RUN_EVERY_MINS)
    code = 'finance.cancel_expired_loans'  # شناسه یکتا برای این job

    def do(self):
        now = timezone.now()

        loans_no_installments = Loan.objects.filter(status="in_progress", created_at__lte=now - timedelta(hours=12)).exclude(installment__isnull=False)

        for loan in loans_no_installments:
            loan.status = "cancelled"
            loan.cancelled_at = now
            loan.save()

        loans_with_unpaid_pishghest = Loan.objects.filter(
            status="in_progress",
            installment__installment_number=1,
            installment__status="unpaid",
            installment__due_date__lte=now  # یعنی مهلت پیش‌قسط گذشته
        )

        for loan in loans_with_unpaid_pishghest:
            loan.status = "cancelled"
            loan.cancelled_at = now
            loan.save()
