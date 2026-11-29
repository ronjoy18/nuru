from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import User, Business, Finances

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