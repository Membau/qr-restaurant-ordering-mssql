from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from apps.catalog.views import CategoryViewSet, ProductViewSet, ProductOptionViewSet, ProductVariantViewSet
from apps.orders.views import CartViewSet, CartItemViewSet, OrderViewSet
from apps.sqlserver.views import sql_menu_search
from apps.core.views import (
    home_page, login_page, landing_page, admin_dashboard, delete_table,
    staff_management, branch_management, customer_management, logout_user, menu_management, reorder_menu, promotion_management, delete_category,
    delete_product, order_management, update_order_status,
    cart_add, cart_remove, cart_submit, call_staff,
    qr_customer_login, qr_customer_register, qr_customer_guest, qr_customer_logout, qr_checkout, qr_table_status, qr_apply_promotion,
    hx_notifications, resolve_call, toggle_table_status,
    table_detail, edit_table_bill, update_table_status, confirm_table_payment, shift_handover,
    platform_dashboard, platform_tenant_create, platform_tenant_toggle,
)

router = DefaultRouter()
router.register(r'categories', CategoryViewSet, basename='category')
router.register(r'products', ProductViewSet, basename='product')
router.register(r'product-options', ProductOptionViewSet, basename='productoption')
router.register(r'product-variants', ProductVariantViewSet, basename='productvariant')
router.register(r'carts', CartViewSet, basename='cart')
router.register(r'cart-items', CartItemViewSet, basename='cartitem')
router.register(r'orders', OrderViewSet, basename='order')

urlpatterns = [
    path('', home_page, name='home'),
    path('login/', login_page, name='login'),
    path('logout/', logout_user, name='logout'),
    path('qr/', landing_page, name='qr_landing'),
    path('qr/cart/add/', cart_add, name='cart_add'),
    path('qr/cart/remove/', cart_remove, name='cart_remove'),
    path('qr/cart/submit/', cart_submit, name='cart_submit'),
    path('qr/call-staff/', call_staff, name='call_staff'),
    path('qr/auth/login/', qr_customer_login, name='qr_customer_login'),
    path('qr/auth/register/', qr_customer_register, name='qr_customer_register'),
    path('qr/auth/guest/', qr_customer_guest, name='qr_customer_guest'),
    path('qr/auth/logout/', qr_customer_logout, name='qr_customer_logout'),
    path('qr/checkout/', qr_checkout, name='qr_checkout'),
    path('qr/table-status/', qr_table_status, name='qr_table_status'),
    path('qr/promotion/apply/', qr_apply_promotion, name='qr_apply_promotion'),

    # Platform Admin (SUPER_ADMIN)
    path('platform-admin/', platform_dashboard, name='platform_dashboard'),
    path('platform-admin/tenants/create/', platform_tenant_create, name='platform_tenant_create'),
    path('platform-admin/tenants/<uuid:tenant_id>/toggle/', platform_tenant_toggle, name='platform_tenant_toggle'),

    # Tenant Admin
    path('tenant-admin/', admin_dashboard, name='admin_dashboard'),
    path('tenant-admin/staff/', staff_management, name='staff_management'),
    path('tenant-admin/branches/', branch_management, name='branch_management'),
    path('tenant-admin/customers/', customer_management, name='customer_management'),
    path('tenant-admin/menu/', menu_management, name='menu_management'),
    path('tenant-admin/menu/search/', sql_menu_search, name='menu_search'),
    path('tenant-admin/menu/reorder/', reorder_menu, name='reorder_menu'),
    path('tenant-admin/promotions/', promotion_management, name='promotion_management'),
    path('tenant-admin/table/<uuid:table_id>/', table_detail, name='table_detail'),
    path('tenant-admin/table/<uuid:table_id>/edit-bill/', edit_table_bill, name='edit_table_bill'),
    path('tenant-admin/table/<uuid:table_id>/confirm-payment/', confirm_table_payment, name='confirm_table_payment'),
    path('tenant-admin/table/<uuid:table_id>/delete/', delete_table, name='delete_table'),
    path('tenant-admin/table/<uuid:table_id>/toggle-status/', toggle_table_status, name='toggle_table_status'),
    path('tenant-admin/table/<uuid:table_id>/set-status/', update_table_status, name='update_table_status'),
    path('tenant-admin/shifts/', shift_handover, name='shift_handover'),
    path('tenant-admin/category/<uuid:category_id>/delete/', delete_category, name='delete_category'),
    path('tenant-admin/product/<uuid:product_id>/delete/', delete_product, name='delete_product'),
    path('tenant-admin/orders/', order_management, name='order_management'),
    path('tenant-admin/orders/<uuid:order_id>/status/', update_order_status, name='update_order_status'),
    path('tenant-admin/notifications/', hx_notifications, name='hx_notifications'),
    path('tenant-admin/notifications/<uuid:call_id>/resolve/', resolve_call, name='resolve_call'),
    path('sql/', include('apps.sqlserver.urls')),
    path('admin/', admin.site.urls),
    path('api/v1/', include(router.urls)),
    
    # Swagger
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
]

from django.conf import settings
from django.conf.urls.static import static

# Serve media files directly — dùng khi không có Nginx (Cloudflare Tunnel)
# Whitenoise chỉ handle static, không handle media
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
