from django_cron import CronJobBase, Schedule
from datetime import timedelta
from django.utils import timezone
from finance.models import Loan, UserGrade
from utils.services import cancel_overdue_loans


class CancelExpiredLoansJob(CronJobBase):
    RUN_EVERY_MINS = 15

    schedule = Schedule(run_every_mins=RUN_EVERY_MINS)
    code = 'finance.cancel_expired_loans'

    def do(self):
        now = timezone.now()

        not_accepted_grades = UserGrade.objects.filter(
            status="completed",
            is_accepted="false",
            achieved_at__lte=now - timedelta(hours=12))

        for user_grade in not_accepted_grades:
            user_grade.status = "cancelled"
            user_grade.save()

        loans_with_unpaid_pishghest = Loan.objects.filter(
            status="in_progress",
            installment__installment_number=1,
            installment__status="unpaid",
            installment__due_date__lte=now  # یعنی مهلت پیش‌قسط گذشته
        )

        for loan in loans_with_unpaid_pishghest:
            loan.user_grade.status = "cancelled"
            loan.user_grade.save()
            loan.status = "cancelled"
            loan.cancelled_at = now
            loan.save()


class CancelOverdueLoans(CronJobBase):
    RUN_EVERY_DAYS = 24 * 60

    schedule = Schedule(run_every_mins=RUN_EVERY_DAYS)
    code = 'finance.cancel_overdue_loans'

    def do(self):
        cancel_overdue_loans()
