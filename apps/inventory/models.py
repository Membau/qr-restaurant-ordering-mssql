from django.db import models
from apps.tenants.models import TenantAwareModel
from apps.catalog.models import Product
from apps.branches.models import Branch

class Inventory(TenantAwareModel):
    branch = models.ForeignKey(Branch, on_delete=models.CASCADE, related_name='inventory')
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='inventory')
    quantity = models.IntegerField(default=0)
    low_stock_threshold = models.IntegerField(default=10)

    class Meta:
        unique_together = ('branch', 'product')

    def __str__(self):
        return f"{self.product.name} at {self.branch.name} - Qty: {self.quantity}"
