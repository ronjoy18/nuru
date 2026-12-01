
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import StockBatch, StockLog, InAppNotification, User, Business, Finances

@receiver(post_save, sender=User)
def send_user_welcome_or_activation_email(sender, instance, created, **kwargs):
    if created:
        # Inform Nuru company of new client sign-in / registration
        # send_mail("New Client Registration", f"User {instance.username} has joined Nuru.", "admin@nurubussiness.com", ["support@nurubussiness.com"])
        
        # Send account activation email with OTP/token link
        # send_mail("Welcome to Nuru Business", "Please activate your account...", "support@nurubussiness.com", [instance.email])
        pass

@receiver(post_save, sender=Business)
def handle_subscription_status_changes(sender, instance, created, **kwargs):
    if not created and instance.subscription_status in ['GRACE', 'SUSPENDED', 'DEACTIVATED']:
        # Notify owner of subscription expiration or warning status
        # send_mail("Nuru Subscription Alert", f"Your subscription for {instance.name} is {instance.subscription_status}", ... )
        pass

@receiver(post_save, sender=Finances)
def notify_nuru_on_theft_alarm(sender, instance, created, **kwargs):
    if instance.state == 'ALARM':
        # Flag internal fraud to Nuru command center & generate downloadable audit data
        pass


# core/signals.py


@receiver(post_save, sender=StockBatch)
def notify_owner_on_stock_discrepancy(sender, instance, created, **kwargs):
    if not created and instance.status == StockBatch.Status.DISCREPANCY:
        owner_user = instance.business.owner.user
        InAppNotification.objects.create(
            user=owner_user,
            title="Stock Discrepancy Flagged!",
            message=f"Staff confirmed quantity mismatch for batch '{instance.product.name}'. Dispatched: {instance.owner_incoming_qty}, Confirmed: {instance.staff_confirmed_qty}."
        )

@receiver(post_save, sender=StockLog)
def notify_owner_on_rejects(sender, instance, created, **kwargs):
    if created and instance.log_type == StockLog.Type.REJECTS:
        owner_user = instance.batch.business.owner.user
        InAppNotification.objects.create(
            user=owner_user,
            title="New Rejects / Loss Logged",
            message=f"Staff logged {instance.quantity} {instance.batch.unit} loss for {instance.batch.product.name}. Reason: {instance.reason}"
        )    