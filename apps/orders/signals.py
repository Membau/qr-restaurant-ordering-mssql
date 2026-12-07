from django.db.models.signals import post_save
from django.dispatch import receiver
from apps.orders.models import Order
from apps.accounts.services import LoyaltyService


@receiver(post_save, sender=Order)
def award_loyalty_points_on_completion(sender, instance: Order, **kwargs):
    if instance.is_paid and instance.user_id and not instance.points_awarded:
        LoyaltyService.award_points_for_order(instance.pk)
