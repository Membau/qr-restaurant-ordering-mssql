from decimal import Decimal, ROUND_HALF_UP
from django.utils import timezone
from apps.accounts.models import CustomerMembership, MembershipTier
from apps.promotions.models import Promotion, PromotionRank


class PromotionService:
    @staticmethod
    def get_available_promotions(tenant, branch=None):
        if not tenant:
            return []
        today = timezone.localdate()
        promos = (
            Promotion.objects.filter(
                tenant=tenant,
                is_active=True,
                start_date__lte=today,
                end_date__gte=today,
            )
            .prefetch_related('branches', 'rank_benefits')
            .order_by('-created_at')
        )
        result = []
        for p in promos:
            branch_ids = [b.id for b in p.branches.all()]
            if not branch_ids or (branch and branch.id in branch_ids):
                result.append(p)
        return result

    @staticmethod
    def validate_and_calculate(tenant, promotion: Promotion, branch, user, subtotal: Decimal) -> tuple[bool, str, Decimal, int]:
        """Validate promotion rules (dates, branch, member rank) and compute (ok, error, discount_amount, bonus_points)."""
        today = timezone.localdate()
        subtotal = Decimal(str(subtotal or 0))

        if not promotion or promotion.tenant_id != getattr(tenant, 'id', None):
            return False, 'Mã khuyến mãi không tồn tại.', Decimal('0.00'), 0

        if not promotion.is_active:
            return False, f'CTKM "{promotion.name}" hiện đang tạm ngưng.', Decimal('0.00'), 0

        if today < promotion.start_date or today > promotion.end_date:
            return (
                False,
                f'CTKM "{promotion.name}" chỉ áp dụng từ {promotion.start_date:%d/%m/%Y} đến {promotion.end_date:%d/%m/%Y}.',
                Decimal('0.00'),
                0,
            )

        # Branch applicability check (Áp dụng tại)
        promo_branch_ids = list(promotion.branches.values_list('id', flat=True))
        if promo_branch_ids:
            if not branch or branch.id not in promo_branch_ids:
                branch_name = branch.name if branch else 'chi nhánh hiện tại'
                return False, f'CTKM "{promotion.name}" không áp dụng tại {branch_name}.', Decimal('0.00'), 0

        # Rank applicability check (PROMOTION_RANK)
        benefits = list(promotion.rank_benefits.all())
        if not benefits:
            return False, f'CTKM "{promotion.name}" chưa cấu hình mức ưu đãi.', Decimal('0.00'), 0

        if user and getattr(user, 'is_authenticated', False):
            membership = CustomerMembership.objects.filter(tenant=tenant, user=user).first()
            user_tier = membership.tier if membership else MembershipTier.NONE
            user_tier_label = MembershipTier(user_tier).label
        else:
            user_tier = MembershipTier.NONE
            user_tier_label = 'Khách vãng lai'

        matched = next((b for b in benefits if b.tier == user_tier), None)
        if not matched:
            allowed_labels = ', '.join(MembershipTier(b.tier).label for b in benefits)
            if not (user and getattr(user, 'is_authenticated', False)):
                return (
                    False,
                    f'CTKM "{promotion.name}" chỉ dành cho thành viên ({allowed_labels}). Vui lòng đăng nhập để áp dụng.',
                    Decimal('0.00'),
                    0,
                )
            return (
                False,
                f'Hạng {user_tier_label} không được hưởng CTKM "{promotion.name}" (áp dụng cho: {allowed_labels}).',
                Decimal('0.00'),
                0,
            )

        discount = Decimal('0.00')
        if matched.discount_percent > 0 and subtotal > 0:
            discount = (subtotal * matched.discount_percent / Decimal('100')).quantize(
                Decimal('1.00'), rounding=ROUND_HALF_UP
            )
            if matched.max_discount > 0 and discount > matched.max_discount:
                discount = Decimal(matched.max_discount)
            if discount > subtotal:
                discount = subtotal

        return True, '', discount, int(matched.bonus_points or 0)
