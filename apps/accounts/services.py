from decimal import Decimal, ROUND_HALF_UP
from django.db import IntegrityError, transaction
from apps.accounts.models import CustomerMembership, MembershipTier, TIER_DISCOUNT_RATES


class LoyaltyService:
    @staticmethod
    def get_membership_for_display(tenant, user) -> dict:
        if not tenant or not user or not user.is_authenticated:
            return {
                'points': 0,
                'tier': MembershipTier.NONE.value,
                'tier_label': MembershipTier.NONE.label,
                'discount_rate': Decimal('0.00'),
                'discount_percent': 0,
            }
        membership = CustomerMembership.objects.filter(
            tenant=tenant, user=user
        ).first()
        if not membership:
            return {
                'points': 0,
                'tier': MembershipTier.NONE.value,
                'tier_label': MembershipTier.NONE.label,
                'discount_rate': Decimal('0.00'),
                'discount_percent': 0,
            }
        rate = membership.discount_rate
        return {
            'points': membership.points,
            'tier': membership.tier,
            'tier_label': membership.get_tier_display(),
            'discount_rate': rate,
            'discount_percent': int(rate * 100),
        }

    @staticmethod
    def calculate_order_pricing(tenant, user, subtotal: Decimal) -> tuple[Decimal, Decimal]:
        subtotal = Decimal(str(subtotal))
        if subtotal <= Decimal('0') or not tenant or not user or not user.is_authenticated:
            return Decimal('0.00'), max(Decimal('0.00'), subtotal)

        membership = CustomerMembership.objects.filter(
            tenant=tenant, user=user
        ).first()
        rate = membership.discount_rate if membership else TIER_DISCOUNT_RATES[MembershipTier.NONE]
        discount_amount = (subtotal * rate).quantize(Decimal('1.00'), rounding=ROUND_HALF_UP)
        final_amount = max(Decimal('0.00'), subtotal - discount_amount)
        return discount_amount, final_amount

    @staticmethod
    def award_points_for_order(order_id) -> int:
        from apps.orders.models import Order

        with transaction.atomic():
            claimed = Order.objects.filter(
                pk=order_id,
                is_paid=True,
                points_awarded=False,
                user__isnull=False,
            ).update(points_awarded=True)

            if claimed == 0:
                return 0

            order = Order.objects.only(
                'id', 'tenant_id', 'user_id', 'final_amount', 'promotion_id'
            ).get(pk=order_id)

            earned_points = max(0, int(Decimal(order.final_amount) // Decimal('1000')))

            bonus_points = 0
            if order.promotion_id:
                from apps.promotions.models import PromotionRank
                existing_m = CustomerMembership.objects.filter(
                    tenant_id=order.tenant_id, user_id=order.user_id
                ).first()
                cur_tier = existing_m.tier if existing_m else MembershipTier.NONE
                pr = PromotionRank.objects.filter(
                    promotion_id=order.promotion_id, tier=cur_tier
                ).first()
                if pr:
                    bonus_points = int(pr.bonus_points or 0)

            total_earned = earned_points + bonus_points

            try:
                with transaction.atomic():
                    membership, created = CustomerMembership.objects.select_for_update().get_or_create(
                        tenant_id=order.tenant_id,
                        user_id=order.user_id,
                        defaults={'points': total_earned},
                    )
            except IntegrityError:
                membership = CustomerMembership.objects.select_for_update().get(
                    tenant_id=order.tenant_id,
                    user_id=order.user_id,
                )
                created = False

            if not created:
                membership.points += total_earned
                membership.save(update_fields=['points', 'tier', 'updated_at'])

            return total_earned
