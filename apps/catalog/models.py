from django.db import models
from apps.tenants.models import TenantAwareModel
from simple_history.models import HistoricalRecords

class Category(TenantAwareModel):
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to='categories/', null=True, blank=True)
    parent = models.ForeignKey('self', on_delete=models.SET_NULL, null=True, blank=True, related_name='subcategories')
    sort_order = models.IntegerField(default=0)
    is_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class Product(TenantAwareModel):
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True, related_name='products')
    name = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    base_price = models.DecimalField(max_digits=15, decimal_places=2)
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    sort_order = models.IntegerField(default=0)
    is_available = models.BooleanField(default=True)
    is_active = models.BooleanField(default=True)
    is_recommended = models.BooleanField(default=False)

    def __str__(self):
        return self.name

    # SEC-015: Audit log — track price changes and soft-deletes
    history = HistoricalRecords()

class ProductOption(TenantAwareModel):
    # E.g., Size, Sugar Level, Ice Level
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='options')
    name = models.CharField(max_length=100)
    is_required = models.BooleanField(default=False)
    allow_multiple = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.product.name} - {self.name}"

class ProductVariant(TenantAwareModel):
    # E.g., Medium (for Size), 50% (for Sugar Level)
    option = models.ForeignKey(ProductOption, on_delete=models.CASCADE, related_name='variants')
    name = models.CharField(max_length=100)
    price_adjustment = models.DecimalField(max_digits=15, decimal_places=2, default=0)

    def __str__(self):
        return f"{self.option.name} - {self.name}"
