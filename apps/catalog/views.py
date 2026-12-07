from rest_framework import viewsets, permissions
from .models import Category, Product, ProductOption, ProductVariant
from .serializers import CategorySerializer, ProductSerializer, ProductOptionSerializer, ProductVariantSerializer
from rest_framework.permissions import IsAuthenticatedOrReadOnly


class IsTenantStaffOrReadOnly(permissions.BasePermission):
    """
    SEC-005: Object-level permission.
    - Safe methods (GET, HEAD, OPTIONS): always allowed.
    - Write methods (POST, PUT, PATCH, DELETE): only allowed when the
      authenticated user belongs to the same tenant as the requested object.
    """
    def has_permission(self, request, view):
        if request.method in permissions.SAFE_METHODS:
            return True
        return request.user and request.user.is_authenticated

    def has_object_permission(self, request, view, obj):
        if request.method in permissions.SAFE_METHODS:
            return True
        # Ensure the object's tenant matches the request tenant
        request_tenant = getattr(request, 'tenant', None)
        return request_tenant is not None and obj.tenant_id == request_tenant.id


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.filter(is_active=True, is_deleted=False)
    serializer_class = CategorySerializer
    permission_classes = [IsTenantStaffOrReadOnly]  # SEC-005

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        return self.queryset.filter(tenant=tenant)


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.filter(is_active=True, is_deleted=False)
    serializer_class = ProductSerializer
    permission_classes = [IsTenantStaffOrReadOnly]  # SEC-005
    filterset_fields = ['category', 'is_recommended']
    search_fields = ['name', 'description']

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        return self.queryset.filter(tenant=tenant)


class ProductOptionViewSet(viewsets.ModelViewSet):
    queryset = ProductOption.objects.filter(is_deleted=False)
    serializer_class = ProductOptionSerializer
    permission_classes = [IsTenantStaffOrReadOnly]  # SEC-005

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        return self.queryset.filter(tenant=tenant)


class ProductVariantViewSet(viewsets.ModelViewSet):
    queryset = ProductVariant.objects.filter(is_deleted=False)
    serializer_class = ProductVariantSerializer
    permission_classes = [IsTenantStaffOrReadOnly]  # SEC-005

    def get_queryset(self):
        # SEC-001: Never expose cross-tenant data; return empty when tenant is unknown
        tenant = getattr(self.request, 'tenant', None)
        if not tenant:
            return self.queryset.none()
        return self.queryset.filter(tenant=tenant)
