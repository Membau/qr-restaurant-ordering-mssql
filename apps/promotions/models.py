from django.db import models
from apps.accounts.models import MembershipTier
from apps.tenants.models import TenantAwareModel
from django.utils import timezone


class Coupon(TenantAwareModel):
    code = models.CharField(max_length=50, unique=True)
    description = models.TextField(blank=True)
    discount_type = models.CharField(max_length=20, choices=[('PERCENTAGE', 'Percentage'), ('FIXED', 'Fixed Amount')])
    discount_value = models.DecimalField(max_digits=15, decimal_places=2)
    valid_from = models.DateTimeField()
    valid_until = models.DateTimeField()
    is_active = models.BooleanField(default=True)
    minimum_order_amount = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    def is_valid(self):
        now = timezone.now()
        return self.is_active and self.valid_from <= now <= self.valid_until

    def __str__(self):
        return f"{self.code} - {self.discount_value}"


class Promotion(TenantAwareModel):
    """Chương trình khuyến mãi theo EERD BTL2 (Áp dụng tại Branch, Ưu đãi theo Rank, Hưởng KM trên Order)."""
    code = models.CharField(max_length=50)
    name = models.CharField(max_length=150)
    condition = models.CharField(max_length=255, blank=True, default='')
    start_date = models.DateField()
    end_date = models.DateField()
    is_active = models.BooleanField(default=True)
    branches = models.ManyToManyField('branches.Branch', blank=True, related_name='promotions')

    class Meta:
        unique_together = ('tenant', 'code')
        ordering = ['-start_date', '-created_at']

    def is_currently_valid(self, check_date=None) -> bool:
        today = check_date or timezone.localdate()
        return self.is_active and self.start_date <= today <= self.end_date

    def __str__(self):
        return f"{self.code} - {self.name}"


class PromotionRank(TenantAwareModel):
    """Ưu đãi của CTKM theo từng hạng thành viên (discount_percent, max_discount, bonus_points)."""
    promotion = models.ForeignKey(Promotion, on_delete=models.CASCADE, related_name='rank_benefits')
    tier = models.CharField(max_length=20, choices=MembershipTier.choices)
    discount_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    max_discount = models.DecimalField(max_digits=12, decimal_places=0, default=0)  # 0 = không giới hạn
    bonus_points = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('promotion', 'tier')

    def __str__(self):
        return f"{self.promotion.code} ({self.get_tier_display()}: {self.discount_percent}%)"
