from django.db import models
from apps.core.models import BaseModel
from django.conf import settings

class Tenant(BaseModel):
    name = models.CharField(max_length=255)
    subdomain = models.CharField(max_length=100, unique=True, help_text="e.g. 'haidilao' for haidilao.membau.com")
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='owned_tenants')
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name

class TenantAwareModel(BaseModel):
    tenant = models.ForeignKey(Tenant, on_delete=models.CASCADE)

    class Meta:
        abstract = True
