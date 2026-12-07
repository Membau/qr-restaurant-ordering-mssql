from decimal import Decimal
from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from apps.core.models import UUIDModel, TimeStampedModel

class UserManager(BaseUserManager):
    def create_user(self, phone_number, password=None, **extra_fields):
        if not phone_number:
            raise ValueError('The Phone Number must be set')
        user = self.model(phone_number=phone_number, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(phone_number, password, **extra_fields)

class User(AbstractUser, UUIDModel, TimeStampedModel):
    username = None # Remove username field
    phone_number = models.CharField(max_length=20, unique=True)
    
    class Role(models.TextChoices):
        SUPER_ADMIN = 'SUPER_ADMIN', 'Super Admin'
        TENANT_OWNER = 'TENANT_OWNER', 'Tenant Owner'
        BRANCH_MANAGER = 'BRANCH_MANAGER', 'Branch Manager'
        STAFF = 'STAFF', 'Staff'
        KITCHEN_STAFF = 'KITCHEN_STAFF', 'Kitchen Staff'
        CASHIER = 'CASHIER', 'Cashier'
        CUSTOMER = 'CUSTOMER', 'Customer'

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER)
    
    # Optional fields for customer profile
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)

    USERNAME_FIELD = 'phone_number'
    REQUIRED_FIELDS = []

    objects = UserManager()

    def __str__(self):
        return f"{self.phone_number} - {self.role}"


class MembershipTier(models.TextChoices):
    NONE = 'NONE', 'Thành viên'        # < 100 pts (0%)
    SILVER = 'SILVER', 'Bạc'           # >= 100 pts (2%)
    GOLD = 'GOLD', 'Vàng'              # >= 500 pts (5%)
    DIAMOND = 'DIAMOND', 'Kim Cương'   # >= 1500 pts (7%)
    BLACK = 'BLACK', 'Đen'             # >= 3000 pts (10%)


TIER_THRESHOLDS = (
    (3000, MembershipTier.BLACK, Decimal('0.10')),
    (1500, MembershipTier.DIAMOND, Decimal('0.07')),
    (500, MembershipTier.GOLD, Decimal('0.05')),
    (100, MembershipTier.SILVER, Decimal('0.02')),
    (0, MembershipTier.NONE, Decimal('0.00')),
)

TIER_DISCOUNT_RATES = {tier: rate for _, tier, rate in TIER_THRESHOLDS}


class CustomerMembership(models.Model):
    tenant = models.ForeignKey(
        'tenants.Tenant',
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='memberships',
    )
    points = models.PositiveIntegerField(default=0)
    tier = models.CharField(
        max_length=16,
        choices=MembershipTier.choices,
        default=MembershipTier.NONE,
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = (('tenant', 'user'),)

    def __str__(self):
        return f"{self.user.phone_number} @ {self.tenant.name} ({self.get_tier_display()} - {self.points}đ)"

    @staticmethod
    def compute_tier(points: int) -> str:
        for min_points, tier, _ in TIER_THRESHOLDS:
            if points >= min_points:
                return tier
        return MembershipTier.NONE

    @property
    def discount_rate(self) -> Decimal:
        return TIER_DISCOUNT_RATES.get(self.tier, Decimal('0.00'))

    def recompute_tier(self) -> None:
        self.tier = self.compute_tier(self.points)

    def save(self, *args, **kwargs):
        self.recompute_tier()
        super().save(*args, **kwargs)
