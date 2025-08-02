from rest_framework import status
from rest_framework.response import Response
import random
from datetime import timedelta
from django.utils import timezone
from django.db import transaction
from finance.models import Installment, Loan, UserWallet, Wallet, Penalty
from django.db import models
import logging
logger = logging.getLogger(__name__)


def cancel_overdue_loans():
    logger.info("Cancel overdue loans started.")
    now = timezone.now()
    overdue_date = now - timedelta(days=7)

    overdue_installments = Installment.objects.filter(
        status="unpaid",
        due_date__lte=overdue_date,
        loan__status="in_progress"
    )

    if not overdue_installments.exists():
        return

    processed_loans = set()

    with transaction.atomic():
        for inst in overdue_installments:
            loan = inst.loan

            if loan.id in processed_loans:
                continue

            paid_installments = loan.installments.filter(status="paid")
            refund_amount = 0

            for p in paid_installments:
                refund_amount += p.amount_due
                if hasattr(p, "penalty"):
                    refund_amount += p.penalty.amount

            user = loan.user_wallet.user
            cash_wallet = UserWallet.objects.get(user=user, wallet__name="cash")
            cash_wallet.amount += refund_amount
            cash_wallet.save()

            loan.status = "cancelled"
            loan.cancelled_at = now
            loan.save()

            if loan.user_grade:
                loan.user_grade.status = "cancelled"
                loan.user_grade.save()

            total_due = loan.installments.aggregate(total=models.Sum('amount_due'))['total'] or 0
            penalty_amount = total_due * 0.10
            penalty, created = Penalty.objects.get_or_create(
                installment=inst,
                defaults={"amount": penalty_amount, "reason": "10% penalty for cancelled loan"}
            )
            if penalty.installment.loan.user_wallet.user.good_customer:
                penalty.installment.loan.user_wallet.user.good_customer = False
                penalty.installment.loan.user_grade.good_customer_level = "0%"
                penalty.installment.loan.user_wallet.user.save()
                penalty.installment.loan.user_grade.save()

            if not created:
                penalty.amount += penalty_amount
                penalty.reason = "Updated with 10% penalty for cancelled loan"
                penalty.save()

            loan.installments.filter(status='unpaid').exclude(id=inst.id).delete()

            processed_loans.add(loan.id)
    logger.info("Processing done.")
