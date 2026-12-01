# core/signals.py
from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import StockBatch, StockLog, InAppNotification, Business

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