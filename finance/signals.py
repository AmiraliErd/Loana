# Django Core:
from django.utils import timezone
from django.db import transaction
from django.db.models.signals import (
post_save,
post_delete
)
from django.dispatch import receiver
from users.models import User
from finance.models import (
Wallet,
UserWallet,
)

#* initialize logger:
import logging
logger = logging.getLogger(__name__)

@receiver(post_save, sender=User)
def create_user_wallets(sender, instance, created, **kwargs):
    if created:
        logger.info(f'INFO LOG: User {instance} created')

        wallets = list(Wallet.objects.all())

        if not wallets:
            wallets = [
                Wallet.objects.get_or_create(name='cash'),
                Wallet.objects.get_or_create(name='gold'),
                Wallet.objects.get_or_create(name='silver')
            ]


        with transaction.atomic():
            UserWallet.objects.bulk_create(
                [UserWallet(user=instance, wallet=wallet) for wallet in wallets]
            )
            logger.info(f'INFO LOG: wallet for user {instance} created \t | \t {timezone.now()}')


@receiver(post_delete, sender=User)
def delete_user_wallets(sender, instance, **kwargs):
    """
    delete user wallets after user deleted.
    """

    user_wallets = UserWallet.objects.filter(user=instance)

    if user_wallets:
        user_wallets.delete()

    logger.critical(f'CRITICAL LOG: User {instance} and all wallets deleted \t | \t {timezone.now()}')