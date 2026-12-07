"""
JSON Store for per-tenant data.

Each tenant has its own JSON file at:
    data/tenants/<subdomain>/db.json

The JSON file is the authoritative export of all tenant-specific (business) data.
Platform data (User, Tenant) remains in SQLite.
"""

import json
import os
import tempfile
import uuid
from datetime import datetime
from decimal import Decimal

from django.conf import settings


# Root directory where all tenant JSON files are stored
TENANT_DATA_DIR = os.path.join(settings.BASE_DIR, 'data', 'tenants')


def _tenant_data_path(subdomain: str) -> str:
    """Return the path to the tenant's JSON file."""
    return os.path.join(TENANT_DATA_DIR, subdomain, 'db.json')


def _json_default(obj):
    """JSON serializer for types not natively handled by json module."""
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    if isinstance(obj, uuid.UUID):
        return str(obj)
    raise TypeError(f"Object of type {type(obj)} is not JSON serializable")


def export_tenant_data(tenant) -> str:
    """
    Export all business data for a tenant to a JSON file.
    Returns the path to the written file.

    Uses atomic write (write to temp file, then rename) to avoid corruption.
    """
    from apps.branches.models import Restaurant, Branch, Table, QRCode, Employee
    from apps.catalog.models import Category, Product, ProductOption, ProductVariant
    from apps.inventory.models import Inventory
    from apps.promotions.models import Coupon
    from apps.orders.models import Order, OrderItem

    restaurant = Restaurant.objects.filter(tenant=tenant).values(
        'id', 'name', 'description', 'contact_phone', 'contact_email'
    ).first()

    branches = list(Branch.objects.filter(tenant=tenant).values(
        'id', 'name', 'address', 'phone', 'is_active',
        'manager__phone_number', 'restaurant__name'
    ))

    tables = list(Table.objects.filter(tenant=tenant).values(
        'id', 'name', 'capacity', 'is_active',
        'branch__name'
    ))

    employees = list(Employee.objects.filter(tenant=tenant).values(
        'id', 'user__phone_number', 'user__role', 'branch__name', 'is_active'
    ))

    categories = list(Category.objects.filter(tenant=tenant, is_active=True).values(
        'id', 'name', 'description', 'sort_order'
    ))

    products = []
    for p in Product.objects.filter(tenant=tenant, is_active=True).values(
        'id', 'name', 'description', 'base_price', 'is_recommended', 'category__name'
    ):
        options = []
        for opt in ProductOption.objects.filter(product_id=p['id']).values(
            'id', 'name', 'is_required', 'allow_multiple'
        ):
            variants = list(ProductVariant.objects.filter(option_id=opt['id']).values(
                'id', 'name', 'price_adjustment'
            ))
            options.append({**opt, 'variants': variants})
        products.append({**p, 'options': options})

    inventory = list(Inventory.objects.filter(tenant=tenant).values(
        'id', 'branch__name', 'product__name', 'quantity', 'low_stock_threshold'
    ))

    coupons = list(Coupon.objects.filter(tenant=tenant, is_active=True).values(
        'id', 'code', 'description', 'discount_type', 'discount_value',
        'valid_from', 'valid_until', 'minimum_order_amount'
    ))

    orders = []
    for o in Order.objects.filter(tenant=tenant).values(
        'id', 'status', 'total_amount', 'discount_amount', 'final_amount',
        'customer_notes', 'created_at', 'branch__name', 'table__name'
    ):
        items = list(OrderItem.objects.filter(order_id=o['id']).values(
            'id', 'product__name', 'variant__name', 'quantity', 'price', 'notes'
        ))
        orders.append({**o, 'items': items})

    payload = {
        'exported_at': datetime.now().isoformat(),
        'tenant': tenant.subdomain,
        'restaurant': restaurant,
        'branches': branches,
        'tables': tables,
        'employees': employees,
        'categories': categories,
        'products': products,
        'inventory': inventory,
        'coupons': coupons,
        'orders': orders,
    }

    output_path = _tenant_data_path(tenant.subdomain)
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Atomic write: write to temp file first, then rename
    dir_name = os.path.dirname(output_path)
    with tempfile.NamedTemporaryFile(
        mode='w', encoding='utf-8', suffix='.json',
        dir=dir_name, delete=False
    ) as tmp:
        json.dump(payload, tmp, ensure_ascii=False, indent=2, default=_json_default)
        tmp_path = tmp.name

    os.replace(tmp_path, output_path)
    return output_path


def load_tenant_data(subdomain: str) -> dict:
    """
    Load and return the JSON data for a tenant.
    Returns an empty dict if the file does not exist.
    """
    path = _tenant_data_path(subdomain)
    if not os.path.exists(path):
        return {}
    with open(path, encoding='utf-8') as f:
        return json.load(f)
