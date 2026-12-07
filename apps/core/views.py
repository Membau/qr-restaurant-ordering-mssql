from django.core.exceptions import ValidationError
from django.shortcuts import render, redirect
from django.contrib.auth import authenticate, login
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit
from apps.tenants.json_store import export_tenant_data
import qrcode


def _try_export(tenant):
    """Export tenant JSON silently — never let failures interrupt the user."""
    if tenant:
        try:
            export_tenant_data(tenant)
        except Exception:
            pass

def home_page(request):
    return render(request, 'index.html')

def _resolve_tenant_for_user(request, user):
    """Resolve an active tenant for the user, preserving a valid session tenant_id."""
    from apps.tenants.models import Tenant

    session_tenant_id = request.session.get('tenant_id')

    if hasattr(user, 'owned_tenants'):
        owned_tenants = user.owned_tenants.filter(is_active=True, is_deleted=False)
        if session_tenant_id:
            try:
                existing = owned_tenants.filter(id=session_tenant_id).first()
                if existing:
                    return existing
            except (ValueError, TypeError, ValidationError):
                pass
        first_tenant = owned_tenants.first()
        if first_tenant:
            return first_tenant

    employee = getattr(user, 'employee_profile', None)
    if employee and getattr(employee, 'is_active', True):
        tenant = getattr(employee, 'tenant', None)
        if not tenant and getattr(employee, 'branch', None):
            tenant = employee.branch.tenant
        if tenant and tenant.is_active and not tenant.is_deleted:
            return tenant

    return None


def _redirect_authenticated_user(request, user):
    """Redirect an authenticated user to the appropriate dashboard without triggering 404."""
    if getattr(user, 'role', None) == 'SUPER_ADMIN':
        return redirect('platform_dashboard')

    tenant = _resolve_tenant_for_user(request, user)
    if tenant:
        request.session['tenant_id'] = str(tenant.id)

        host = request.get_host().split(':')[0]  # strip port
        real_base_domains = ['membau.site', 'membau.com']
        is_production = any(host == b or host.endswith('.' + b) for b in real_base_domains)

        if is_production:
            root = next(b for b in real_base_domains if host == b or host.endswith('.' + b))
            protocol = 'https' if request.is_secure() else 'http'
            return redirect(f'{protocol}://{tenant.subdomain}.{root}/tenant-admin/')

        return redirect('admin_dashboard')

    return render(request, 'login.html', {'error': 'Tài khoản chưa được gắn với cửa hàng nào.'})


def login_page(request):
    if request.user.is_authenticated:
        return _redirect_authenticated_user(request, request.user)

    if request.method == 'POST':
        phone_number = request.POST.get('phone_number')
        password = request.POST.get('password')
        user = authenticate(request, username=phone_number, password=password)
        if user is not None:
            login(request, user)
            return _redirect_authenticated_user(request, user)
        else:
            return render(request, 'login.html', {'error': 'Số điện thoại hoặc mật khẩu không đúng.'})

    return render(request, 'login.html')


def logout_user(request):
    from django.contrib.auth import logout
    logout(request)
    request.session.flush() # Clear session just in case
    return redirect('login')

def _get_table_active_orders(table):
    from apps.orders.models import Order
    qs = Order.objects.filter(
        table=table,
        created_at__gte=table.updated_at,
        is_paid=False,
    ).exclude(status='CANCELLED')
    if table.last_paid_at:
        qs = qs.filter(created_at__gt=table.last_paid_at)
    return qs.prefetch_related('items__product').order_by('-created_at')


def landing_page(request):
    import json
    from apps.branches.models import Table
    from apps.catalog.models import Category, Product
    from apps.accounts.services import LoyaltyService

    table_id = request.GET.get('table_id')
    table = None
    if table_id:
        table = Table.objects.filter(id=table_id).first()

    # Scope catalog to this table's tenant
    tenant = getattr(request, 'tenant', None)
    if table and not tenant:
        tenant = table.tenant

    categories = Category.objects.filter(tenant=tenant, is_active=True).order_by('sort_order', 'name') if tenant else Category.objects.none()
    products = (
        Product.objects.filter(tenant=tenant, is_active=True)
        .select_related('category')
        .prefetch_related('options__variants')
        .order_by('category__sort_order', 'category__name', 'sort_order', 'name')
        if tenant else Product.objects.none()
    )
    recommended_products = [p for p in products if p.is_recommended]

    products_options_map = {}
    for p in products:
        opts = []
        for opt in p.options.all():
            vars_list = [
                {
                    'id': str(v.id),
                    'name': v.name,
                    'price_adjustment': float(v.price_adjustment),
                }
                for v in opt.variants.all()
            ]
            if vars_list:
                opts.append({
                    'id': str(opt.id),
                    'name': opt.name,
                    'is_required': opt.is_required,
                    'allow_multiple': opt.allow_multiple,
                    'variants': vars_list,
                })
        if opts:
            products_options_map[str(p.id)] = opts
    products_options_json = json.dumps(products_options_map)

    # Cart stored in session as {product_id: quantity}
    cart = request.session.get('cart', {})
    cart_json = json.dumps(cart)

    # Already-ordered product IDs for this table (active orders)
    ordered_product_ids = []
    active_orders = []
    total_bill = 0
    if table:
        active_orders = list(_get_table_active_orders(table))

        pending_orders = [o for o in active_orders if o.status in ['PENDING', 'CONFIRMED', 'COOKING', 'SERVING']]
        ordered_product_ids = list(set(
            str(oi.product_id)
            for o in pending_orders
            for oi in o.items.all()
        ))
        total_bill = sum(o.final_amount for o in active_orders)

    cart_count = sum(cart.values())
    membership = LoyaltyService.get_membership_for_display(tenant, request.user)
    show_loyalty_prompt = (
        not request.user.is_authenticated
        and not request.session.get('qr_guest_mode', False)
    )

    from apps.promotions.services import PromotionService
    available_promotions = PromotionService.get_available_promotions(
        tenant, table.branch if table else None
    )
    applied_promotion_code = request.session.get('qr_promotion_code', '')

    context = {
        'table': table,
        'table_id': table_id,
        'categories': categories,
        'products': products,
        'recommended_products': recommended_products,
        'products_options_json': products_options_json,
        'cart': cart,
        'cart_json': cart_json,
        'cart_count': cart_count,
        'ordered_product_ids': ordered_product_ids,
        'active_orders': active_orders,
        'total_bill': total_bill,
        'membership': membership,
        'show_loyalty_prompt': show_loyalty_prompt,
        'available_promotions': available_promotions,
        'applied_promotion_code': applied_promotion_code,
    }
    return render(request, 'customer/landing.html', context)



@require_POST
def cart_add(request):
    """Add or increment a product (with optional variants) in session cart."""
    import json
    data = json.loads(request.body)
    cart_key = str(data.get('cart_key', '') or '')
    product_id = str(data.get('product_id', '') or '')
    variant_ids = data.get('variant_ids') or []
    qty = int(data.get('quantity', 1))

    if not cart_key:
        if not product_id:
            return JsonResponse({'error': 'Missing product_id'}, status=400)
        clean_vids = sorted({str(v).strip() for v in variant_ids if str(v).strip()})
        cart_key = f"{product_id}__{','.join(clean_vids)}" if clean_vids else product_id

    cart = request.session.get('cart', {})
    new_qty = cart.get(cart_key, 0) + qty
    if new_qty <= 0:
        cart.pop(cart_key, None)
        new_qty = 0
    else:
        cart[cart_key] = new_qty
    request.session['cart'] = cart
    request.session.modified = True

    total_items = sum(cart.values())
    return JsonResponse({'success': True, 'cart_count': total_items, 'qty': new_qty, 'cart_key': cart_key})


@require_POST
def cart_remove(request):
    """Remove a product or cart line from session cart."""
    import json
    data = json.loads(request.body)
    cart_key = str(data.get('cart_key') or data.get('product_id') or '')

    cart = request.session.get('cart', {})
    if cart_key in cart:
        del cart[cart_key]
        request.session['cart'] = cart
        request.session.modified = True

    return JsonResponse({'success': True, 'cart_count': sum(cart.values())})


@require_POST
@ratelimit(key='ip', rate='10/m', block=True)  # SEC-004: Prevent DoS spam
def cart_submit(request):
    """Submit cart as an Order."""
    from apps.branches.models import Table, Branch
    from apps.catalog.models import Product, ProductVariant
    from apps.orders.models import Order, OrderItem
    from apps.accounts.services import LoyaltyService
    from decimal import Decimal

    table_id = request.POST.get('table_id')
    table = Table.objects.filter(id=table_id).first() if table_id else None
    if not table:
        return JsonResponse({'error': 'Không tìm thấy bàn'}, status=400)
    if not table.is_active:
        return JsonResponse({'error': 'Bàn đang bị khóa'}, status=403)

    cart = request.session.get('cart', {})
    if not cart:
        return JsonResponse({'error': 'Giỏ hàng trống'}, status=400)

    tenant = table.tenant
    branch = Branch.objects.filter(tenant=tenant).first()
    customer = request.user if request.user.is_authenticated else None

    order = Order.objects.create(
        tenant=tenant,
        branch=branch,
        table=table,
        user=customer,
        status='PENDING',
    )

    total = Decimal('0')
    for cart_key, qty in cart.items():
        if '__' in cart_key:
            product_id, variant_part = cart_key.split('__', 1)
            raw_vids = [v for v in variant_part.split(',') if v]
        else:
            product_id = cart_key
            raw_vids = []

        try:
            product = Product.objects.get(id=product_id, tenant=tenant)
        except (Product.DoesNotExist, ValueError, ValidationError):
            continue

        if not product.is_available:
            order.delete()
            return JsonResponse(
                {'error': f'Món "{product.name}" hiện đã hết hàng, vui lòng bỏ khỏi giỏ hàng.'},
                status=400,
            )

        selected_variants = []
        if raw_vids:
            selected_variants = list(
                ProductVariant.objects.select_related('option').filter(
                    id__in=raw_vids,
                    tenant=tenant,
                    option__product=product,
                )
            )

        extra_price = sum((v.price_adjustment for v in selected_variants), Decimal('0'))
        unit_price = max(Decimal('0'), product.base_price + extra_price)
        line_price = unit_price * qty
        total += line_price
        variant_notes = ', '.join(f"{v.option.name}: {v.name}" for v in selected_variants)

        OrderItem.objects.create(
            tenant=tenant,
            order=order,
            product=product,
            variant=selected_variants[0] if selected_variants else None,
            quantity=qty,
            price=unit_price,
            notes=variant_notes,
        )

    discount_amount, final_amount = LoyaltyService.calculate_order_pricing(
        tenant, customer, total
    )
    applied_promo = None
    promo_code = (request.POST.get('promotion_code') or request.session.get('qr_promotion_code') or '').strip().upper()
    if promo_code:
        from apps.promotions.models import Promotion
        from apps.promotions.services import PromotionService
        promo = Promotion.objects.filter(tenant=tenant, code__iexact=promo_code).first()
        if promo:
            ok, _err, promo_discount, _bonus = PromotionService.validate_and_calculate(
                tenant, promo, table.branch or branch, customer, total
            )
            if ok:
                applied_promo = promo
                if promo_discount > discount_amount:
                    discount_amount = promo_discount
                    final_amount = max(Decimal('0.00'), total - discount_amount)

    order.promotion = applied_promo
    order.total_amount = total
    order.discount_amount = discount_amount
    order.final_amount = final_amount
    order.save()

    # Clear cart & applied promotion
    request.session['cart'] = {}
    request.session.pop('qr_promotion_code', None)
    request.session.modified = True

    _try_export(tenant)
    return JsonResponse({
        'success': True,
        'order_id': str(order.id),
        'total_amount': str(order.total_amount),
        'discount_amount': str(order.discount_amount),
        'final_amount': str(order.final_amount),
        'promotion_code': applied_promo.code if applied_promo else None,
    })


@require_POST
def qr_apply_promotion(request):
    """Validate and apply (or clear) a promotion code against the current QR cart."""
    import json
    from decimal import Decimal
    from apps.branches.models import Table, Branch
    from apps.catalog.models import Product, ProductVariant
    from apps.promotions.models import Promotion
    from apps.promotions.services import PromotionService

    try:
        payload = json.loads(request.body.decode('utf-8')) if request.body else {}
    except (ValueError, UnicodeDecodeError):
        payload = {}

    table_id = payload.get('table_id') or request.POST.get('table_id')
    code = (payload.get('code') or request.POST.get('code') or '').strip().upper()

    if not code:
        request.session.pop('qr_promotion_code', None)
        request.session.modified = True
        return JsonResponse({'success': True, 'cleared': True, 'discount_amount': '0', 'bonus_points': 0})

    table = Table.objects.select_related('tenant', 'branch').filter(id=table_id).first() if table_id else None
    tenant = table.tenant if table else getattr(request, 'tenant', None)
    if not tenant:
        return JsonResponse({'success': False, 'error': 'Không xác định được cửa hàng.'}, status=400)

    promo = Promotion.objects.filter(tenant=tenant, code__iexact=code).first()
    if not promo:
        return JsonResponse({'success': False, 'error': f'Không tìm thấy mã khuyến mãi "{code}".'}, status=400)

    # Calculate current session cart subtotal
    cart = request.session.get('cart', {})
    subtotal = Decimal('0')
    for cart_key, qty in cart.items():
        if '__' in cart_key:
            product_id, var_part = cart_key.split('__', 1)
            raw_vids = [v for v in var_part.split(',') if v]
        else:
            product_id, raw_vids = cart_key, []
        try:
            product = Product.objects.get(id=product_id, tenant=tenant)
        except (Product.DoesNotExist, ValueError, ValidationError):
            continue

        if not product.is_available:
            order.delete()
            return JsonResponse(
                {'error': f'Món "{product.name}" hiện đã hết hàng, vui lòng bỏ khỏi giỏ hàng.'},
                status=400,
            )
        extra = Decimal('0')
        if raw_vids:
            extra = sum(
                (v.price_adjustment for v in ProductVariant.objects.filter(id__in=raw_vids, tenant=tenant, option__product=product)),
                Decimal('0'),
            )
        subtotal += max(Decimal('0'), product.base_price + extra) * qty

    branch = (table.branch if table else None) or Branch.objects.filter(tenant=tenant).first()
    customer = request.user if request.user.is_authenticated else None
    ok, err_msg, discount_amount, bonus_points = PromotionService.validate_and_calculate(
        tenant, promo, branch, customer, subtotal
    )
    if not ok:
        return JsonResponse({'success': False, 'error': err_msg}, status=400)

    request.session['qr_promotion_code'] = promo.code
    request.session.modified = True
    return JsonResponse({
        'success': True,
        'promotion': {
            'id': str(promo.id),
            'code': promo.code,
            'name': promo.name,
            'condition': promo.condition,
        },
        'subtotal': str(subtotal),
        'discount_amount': str(discount_amount),
        'final_total': str(max(Decimal('0.00'), subtotal - discount_amount)),
        'bonus_points': bonus_points,
    })


def _resolve_qr_tenant(request, table_id):
    from apps.branches.models import Table
    if table_id:
        table = Table.objects.filter(id=table_id).select_related('tenant').first()
        if table:
            return table.tenant
    return getattr(request, 'tenant', None)


@require_POST
def qr_customer_login(request):
    from apps.accounts.models import CustomerMembership
    phone_number = (request.POST.get('phone_number') or '').strip()
    password = request.POST.get('password') or ''
    table_id = request.POST.get('table_id') or ''

    user = authenticate(request, username=phone_number, password=password)
    if user is None:
        return JsonResponse({'success': False, 'error': 'Số điện thoại hoặc mật khẩu không đúng.'}, status=400)

    login(request, user)
    request.session['qr_guest_mode'] = False
    tenant = _resolve_qr_tenant(request, table_id)
    if tenant:
        CustomerMembership.objects.get_or_create(tenant=tenant, user=user)
    return JsonResponse({'success': True})


@require_POST
def qr_customer_register(request):
    from django.contrib.auth import get_user_model
    from apps.accounts.models import CustomerMembership
    User = get_user_model()

    phone_number = (request.POST.get('phone_number') or '').strip()
    password = request.POST.get('password') or ''
    table_id = request.POST.get('table_id') or ''

    if not phone_number or not password:
        return JsonResponse({'success': False, 'error': 'Vui lòng nhập đầy đủ số điện thoại và mật khẩu.'}, status=400)

    if User.objects.filter(phone_number=phone_number).exists():
        return JsonResponse({'success': False, 'error': 'Số điện thoại đã được đăng ký. Vui lòng đăng nhập.'}, status=400)

    user = User.objects.create_user(
        phone_number=phone_number,
        password=password,
        role=User.Role.CUSTOMER,
    )
    login(request, user)
    request.session['qr_guest_mode'] = False
    tenant = _resolve_qr_tenant(request, table_id)
    if tenant:
        CustomerMembership.objects.get_or_create(tenant=tenant, user=user)
    return JsonResponse({'success': True})


@require_POST
def qr_customer_guest(request):
    request.session['qr_guest_mode'] = True
    request.session.modified = True
    return JsonResponse({'success': True})


@require_POST
def qr_checkout(request):
    import json
    from decimal import Decimal
    from django.db import transaction
    from django.db.models import Sum
    from django.db.models.functions import Coalesce
    from apps.branches.models import Table, Branch
    from apps.orders.models import Order, TableCall

    table_id = request.POST.get('table_id')
    payment_method = request.POST.get('payment_method')

    if (not table_id or not payment_method) and request.body:
        try:
            payload = json.loads(request.body.decode('utf-8'))
            table_id = table_id or payload.get('table_id')
            payment_method = payment_method or payload.get('payment_method')
        except (ValueError, UnicodeDecodeError):
            pass

    payment_labels = {
        'CASH': 'Tiền mặt tại quầy',
        'TRANSFER': 'Chuyển khoản QR',
    }
    if not table_id:
        return JsonResponse({'success': False, 'error': 'Thiếu thông tin bàn.'}, status=400)
    if payment_method not in payment_labels:
        return JsonResponse({'success': False, 'error': 'Phương thức thanh toán không hợp lệ.'}, status=400)

    try:
        table = Table.objects.select_related('tenant', 'branch').filter(
            id=table_id, is_active=True
        ).first()
    except (ValueError, ValidationError):
        table = None

    if not table:
        return JsonResponse({'success': False, 'error': 'Bàn không tồn tại hoặc đã đóng.'}, status=400)

    with transaction.atomic():
        active_orders = _get_table_active_orders(table)

        if not active_orders.exists():
            return JsonResponse({'success': False, 'error': 'Bàn chưa có món nào để thanh toán.'}, status=400)

        total_bill = active_orders.aggregate(
            total=Coalesce(Sum('final_amount'), Decimal('0'))
        )['total']

        branch = table.branch or Branch.objects.filter(tenant=table.tenant).first()
        note = f"Yêu cầu thanh toán ({payment_labels[payment_method]}) - {total_bill:,.0f}₫"
        TableCall.objects.create(
            tenant=table.tenant,
            branch=branch,
            table=table,
            note=note,
        )

    _try_export(table.tenant)
    return JsonResponse({
        'success': True,
        'message': f'Đã gửi yêu cầu thanh toán ({payment_labels[payment_method]}). Nhân viên sẽ hỗ trợ ngay!',
        'total_bill': str(total_bill),
        'payment_method': payment_method,
    })


def qr_table_status(request):
    from decimal import Decimal
    from apps.branches.models import Table
    from apps.accounts.services import LoyaltyService

    table_id = request.GET.get('table_id')
    if not table_id:
        return JsonResponse({'error': 'Missing table_id'}, status=400)

    try:
        table = Table.objects.select_related('tenant').filter(id=table_id).first()
    except (ValueError, ValidationError):
        table = None

    if not table:
        return JsonResponse({'error': 'Table not found'}, status=404)

    active_orders = list(_get_table_active_orders(table)) if table.is_active else []
    total_bill = sum((o.final_amount for o in active_orders), Decimal('0'))
    membership = (
        LoyaltyService.get_membership_for_display(table.tenant, request.user)
        if request.user.is_authenticated
        else None
    )

    return JsonResponse({
        'is_active': table.is_active,
        'last_paid_at': table.last_paid_at.isoformat() if table.last_paid_at else None,
        'active_orders_count': len(active_orders),
        'total_bill': str(total_bill),
        'membership': membership,
    })


@require_POST
def qr_customer_logout(request):
    from django.contrib.auth import logout
    logout(request)
    request.session['qr_guest_mode'] = True
    request.session.modified = True
    return JsonResponse({'success': True})


@require_POST
@ratelimit(key='ip', rate='5/m', block=True)  # SEC-004: Prevent kitchen DoS
def call_staff(request):
    """Signal that a table needs staff assistance."""
    from apps.branches.models import Table
    from apps.orders.models import TableCall
    
    table_id = request.POST.get('table_id')
    if not table_id:
        return JsonResponse({'error': 'Missing table_id'}, status=400)
    
    table = Table.objects.filter(id=table_id).first()
    if table:
        if not table.is_active:
            return JsonResponse({'error': 'Bàn đang bị khóa'}, status=403)
        tenant = getattr(request, 'tenant', None) or table.tenant
        call, created = TableCall.objects.get_or_create(
            tenant=tenant,
            branch=table.branch,
            table=table,
            is_resolved=False
        )
        _try_export(tenant)
        return JsonResponse({'success': True, 'message': 'Nhân viên sẽ đến ngay!'})
    return JsonResponse({'error': 'Table not found'}, status=404)

@login_required(login_url='login')  # SEC-007: Protect polling endpoint from expired sessions
def hx_notifications(request):
    from apps.orders.models import TableCall
    calls = TableCall.objects.filter(tenant=request.tenant, is_resolved=False).order_by('created_at')
    return render(request, 'admin/partials/notifications.html', {'calls': calls})

@login_required(login_url='login')  # SEC-005: Prevent unauthenticated resolve
@require_POST
def resolve_call(request, call_id):
    from apps.orders.models import TableCall
    call = TableCall.objects.filter(id=call_id, tenant=request.tenant).first()
    if call:
        call.is_resolved = True
        call.save()
        _try_export(request.tenant)
    return JsonResponse({'success': True})

from io import BytesIO
from django.core.files import File
import uuid

@login_required(login_url='login')
def admin_dashboard(request):
    from apps.branches.models import Table, Branch, QRCode
    from apps.orders.models import Order
    from django.utils import timezone
    from decimal import Decimal
    from django.db.models import Count, Q

    tenant = request.tenant
    branch = Branch.objects.filter(tenant=tenant).first() if tenant else None

    if request.method == 'POST':
        table_name = request.POST.get('table_name')
        if table_name and tenant:
            table = Table.objects.create(
                tenant=tenant,
                branch=branch,
                name=table_name,
                capacity=request.POST.get('capacity', 4)
            )

            # Tạo QR Code dạng URL dẫn tới trang chọn món
            qr_url = request.build_absolute_uri(f"/qr/?table_id={table.id}")
            img = qrcode.make(qr_url)
            buffer = BytesIO()
            img.save(buffer, format="PNG")

            qr_obj = QRCode(
                tenant=table.tenant,
                table=table,
                code=qr_url
            )
            qr_obj.image.save(f"qr_table_{table.id}.png", File(buffer), save=True)

            _try_export(tenant)
            return redirect('admin_dashboard')

    tables = Table.objects.filter(is_deleted=False).annotate(
        active_order_count=Count('order', filter=Q(order__status__in=['PENDING', 'CONFIRMED', 'COOKING', 'SERVING']))
    )
    if tenant:
        tables = tables.filter(tenant=tenant)

    # Real stats
    today = timezone.now().date()
    orders_today = Order.objects.filter(tenant=tenant, created_at__date=today) if tenant else Order.objects.none()
    revenue_today = sum(o.final_amount for o in orders_today.filter(status='COMPLETED')) or Decimal('0')
    pending_orders = Order.objects.filter(tenant=tenant, status__in=['PENDING', 'CONFIRMED', 'COOKING', 'SERVING']).count() if tenant else 0
    total_tables = tables.count()

    context = {
        'tables': tables,
        'revenue_today': revenue_today,
        'orders_today_count': orders_today.count(),
        'pending_orders': pending_orders,
        'total_tables': total_tables,
    }
    return render(request, 'admin/dashboard.html', context)

@login_required(login_url='login')
def toggle_table_status(request, table_id):
    from apps.branches.models import Table
    from apps.orders.models import Order, TableCall
    if request.method == 'POST':
        table = Table.objects.filter(id=table_id, tenant=getattr(request, 'tenant', None)).first()
        if table:
            if table.is_active:
                # Closing table -> reset state
                Order.objects.filter(
                    table=table,
                    status__in=['PENDING', 'CONFIRMED', 'COOKING', 'SERVING']
                ).update(status='CANCELLED')
                
                TableCall.objects.filter(
                    table=table,
                    is_resolved=False
                ).update(is_resolved=True)
                
            table.is_active = not table.is_active
            table.save()
            _try_export(getattr(request, 'tenant', None))
    return redirect('admin_dashboard')

@login_required(login_url='login')
def table_detail(request, table_id):
    from apps.branches.models import Table
    from apps.catalog.models import Product
    from decimal import Decimal
    
    tenant = getattr(request, 'tenant', None)
    table = Table.objects.filter(id=table_id, tenant=tenant).first()
    
    if not table:
        return redirect('admin_dashboard')
        
    active_orders = list(_get_table_active_orders(table))
    
    total_bill = sum(order.final_amount for order in active_orders) or Decimal('0')
    pending_count = sum(1 for order in active_orders if order.status in ['PENDING', 'CONFIRMED', 'COOKING', 'SERVING'])
    has_checkout_request = False
    if table.is_active:
        from apps.orders.models import TableCall
        has_checkout_request = TableCall.objects.filter(
            table=table, is_resolved=False, note__startswith='Yêu cầu thanh toán'
        ).exists()

    menu_products = (
        Product.objects.filter(tenant=tenant, is_active=True)
        .select_related('category')
        .order_by('category__sort_order', 'category__name', 'sort_order', 'name')
        if tenant else Product.objects.none()
    )
    
    context = {
        'table': table,
        'active_orders': active_orders,
        'total_bill': total_bill,
        'pending_count': pending_count,
        'has_checkout_request': has_checkout_request,
        'just_paid': bool(table.is_active and table.last_paid_at and not active_orders),
        'menu_products': menu_products,
    }
    return render(request, 'admin/table_detail.html', context)


def _recalculate_order_totals(tenant, order):
    from decimal import Decimal
    from apps.accounts.services import LoyaltyService
    from apps.orders.models import Order, OrderItem

    items = list(OrderItem.objects.filter(order=order))
    if not items:
        order.status = Order.Status.CANCELLED
        order.total_amount = Decimal('0')
        order.discount_amount = Decimal('0')
        order.final_amount = Decimal('0')
        order.save(update_fields=['status', 'total_amount', 'discount_amount', 'final_amount'])
        return

    subtotal = sum((item.price * item.quantity for item in items), Decimal('0'))
    discount_amount, final_amount = LoyaltyService.calculate_order_pricing(
        tenant, order.user, subtotal
    )
    order.total_amount = subtotal
    order.discount_amount = discount_amount
    order.final_amount = final_amount
    order.save(update_fields=['total_amount', 'discount_amount', 'final_amount'])


@login_required(login_url='login')
@require_POST
def edit_table_bill(request, table_id):
    from django.db import transaction
    from apps.branches.models import Table, Branch
    from apps.catalog.models import Product
    from apps.orders.models import Order, OrderItem

    tenant = getattr(request, 'tenant', None)
    table = Table.objects.filter(id=table_id, tenant=tenant, is_active=True).first()
    if not table:
        return redirect('admin_dashboard')

    action = request.POST.get('action', '')

    with transaction.atomic():
        if action in ('update_item', 'remove_item'):
            item_id = request.POST.get('item_id')
            item = (
                OrderItem.objects.select_related('order')
                .filter(id=item_id, order__table=table, order__tenant=tenant, order__is_paid=False)
                .exclude(order__status=Order.Status.CANCELLED)
                .first()
            )
            if item:
                order = item.order
                if action == 'remove_item':
                    OrderItem.objects.filter(pk=item.pk).delete()
                else:
                    try:
                        new_qty = int(request.POST.get('quantity', item.quantity))
                    except (TypeError, ValueError):
                        new_qty = item.quantity
                    if new_qty <= 0:
                        OrderItem.objects.filter(pk=item.pk).delete()
                    else:
                        item.quantity = new_qty
                        item.save(update_fields=['quantity'])
                _recalculate_order_totals(tenant, order)

        elif action == 'add_item':
            product_id = request.POST.get('product_id')
            order_id = request.POST.get('order_id')
            try:
                qty = max(1, int(request.POST.get('quantity', 1)))
            except (TypeError, ValueError):
                qty = 1

            product = Product.objects.filter(id=product_id, tenant=tenant, is_active=True).first()
            if product:
                order = None
                if order_id:
                    order = (
                        _get_table_active_orders(table)
                        .filter(id=order_id)
                        .first()
                    )
                if not order:
                    order = _get_table_active_orders(table).first()
                if not order:
                    branch = table.branch or Branch.objects.filter(tenant=tenant).first()
                    order = Order.objects.create(
                        tenant=tenant,
                        branch=branch,
                        table=table,
                        status=Order.Status.CONFIRMED,
                    )

                existing_item = order.items.filter(product=product).first()
                if existing_item:
                    existing_item.quantity += qty
                    existing_item.save(update_fields=['quantity'])
                else:
                    OrderItem.objects.create(
                        tenant=tenant,
                        order=order,
                        product=product,
                        quantity=qty,
                        price=product.base_price,
                    )
                _recalculate_order_totals(tenant, order)

    _try_export(tenant)
    return redirect('table_detail', table_id=table.id)


@login_required(login_url='login')
@require_POST
def confirm_table_payment(request, table_id):
    from django.db import transaction
    from django.utils import timezone
    from apps.branches.models import Table
    from apps.orders.models import Order, TableCall
    from apps.accounts.services import LoyaltyService

    tenant = getattr(request, 'tenant', None)
    table = Table.objects.filter(id=table_id, tenant=tenant, is_active=True).first()
    if not table:
        return redirect('admin_dashboard')

    with transaction.atomic():
        session_orders_qs = Order.objects.select_for_update().filter(
            table=table,
            created_at__gte=table.updated_at,
            is_paid=False,
            status__in=['PENDING', 'CONFIRMED', 'COOKING', 'SERVING', 'COMPLETED'],
        )
        if table.last_paid_at:
            session_orders_qs = session_orders_qs.filter(created_at__gt=table.last_paid_at)

        session_orders = list(session_orders_qs)
        latest_created = None
        for order in session_orders:
            order.status = Order.Status.COMPLETED
            order.is_paid = True
            order.save(update_fields=['status', 'is_paid'])
            LoyaltyService.award_points_for_order(order.id)
            if latest_created is None or order.created_at > latest_created:
                latest_created = order.created_at

        TableCall.objects.filter(table=table, is_resolved=False).update(is_resolved=True)

        paid_at = timezone.now()
        if latest_created and latest_created > paid_at:
            paid_at = latest_created
        table.last_paid_at = paid_at
        table.save(update_fields=['last_paid_at'])

    _try_export(tenant)
    return redirect('table_detail', table_id=table.id)


@login_required(login_url='login')
@require_POST
def update_table_status(request, table_id):
    from apps.branches.models import Table
    tenant = getattr(request, 'tenant', None)
    table = Table.objects.filter(id=table_id, tenant=tenant).first()
    if table:
        new_status = request.POST.get('status', '')
        valid = {c[0] for c in Table.Status.choices}
        if new_status in valid:
            table.status = new_status
            table.is_active = new_status in (Table.Status.AVAILABLE, Table.Status.OCCUPIED)
            table.save(update_fields=['status', 'is_active', 'updated_at'])
            _try_export(tenant)
    return redirect('table_detail', table_id=table_id)


@login_required(login_url='login')
def branch_management(request):
    from django.db.models import Q
    from django.http import HttpResponseForbidden
    from apps.accounts.models import User
    from apps.branches.models import Branch, Restaurant

    tenant = getattr(request, 'tenant', None)
    if request.user.role not in ('TENANT_OWNER', 'BRANCH_MANAGER'):
        return HttpResponseForbidden('<h1>403 Forbidden</h1><p>Bạn không có quyền quản lý chi nhánh.</p>')

    if tenant:
        manager_filter = Q(
            employee_profile__tenant=tenant,
            role__in=('TENANT_OWNER', 'BRANCH_MANAGER'),
        )
        if tenant.owner_id:
            manager_filter |= Q(id=tenant.owner_id)
        managers = User.objects.filter(manager_filter).distinct().order_by('phone_number')
    else:
        managers = User.objects.none()

    if request.method == 'POST' and tenant:
        action = request.POST.get('action')
        if action == 'add_branch':
            name = (request.POST.get('name') or '').strip()
            address = (request.POST.get('address') or '').strip()
            phone = (request.POST.get('phone') or '').strip()
            manager_id = request.POST.get('manager_id') or None
            if name and address:
                restaurant = Restaurant.objects.filter(tenant=tenant).first()
                if not restaurant:
                    restaurant = Restaurant.objects.create(tenant=tenant, name=tenant.name)
                manager = managers.filter(id=manager_id).first() if manager_id else None
                Branch.objects.create(
                    tenant=tenant,
                    restaurant=restaurant,
                    name=name,
                    address=address,
                    phone=phone,
                    manager=manager,
                )
                _try_export(tenant)
        elif action == 'update_branch':
            branch_id = request.POST.get('branch_id')
            branch = Branch.objects.filter(id=branch_id, tenant=tenant).first()
            if branch:
                name = (request.POST.get('name') or '').strip()
                address = (request.POST.get('address') or '').strip()
                phone = (request.POST.get('phone') or '').strip()
                manager_id = request.POST.get('manager_id') or None
                if name:
                    branch.name = name
                if address:
                    branch.address = address
                branch.phone = phone
                branch.manager = managers.filter(id=manager_id).first() if manager_id else None
                branch.save()
                _try_export(tenant)
        return redirect('branch_management')

    branches = Branch.objects.filter(tenant=tenant).select_related('manager') if tenant else Branch.objects.none()
    context = {
        'branches': branches,
        'managers': managers,
    }
    return render(request, 'admin/branches.html', context)


@login_required(login_url='login')
def shift_handover(request):
    from datetime import date, time
    from django.db import IntegrityError
    from django.utils import timezone
    from apps.branches.models import Branch, Employee, ShiftRecord, WorkShift

    tenant = getattr(request, 'tenant', None)
    if not tenant:
        return redirect('admin_dashboard')

    current_shift = ShiftRecord.objects.filter(
        tenant=tenant,
        user=request.user,
        status=ShiftRecord.Status.OPEN,
    ).first()

    can_schedule = request.user.role in ('TENANT_OWNER', 'BRANCH_MANAGER')
    shift_error = ''

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'start_shift' and not current_shift:
            employee_profile = getattr(request.user, 'employee_profile', None)
            branch = employee_profile.branch if employee_profile else None
            ShiftRecord.objects.create(
                tenant=tenant,
                branch=branch,
                user=request.user,
                status=ShiftRecord.Status.OPEN,
            )
            _try_export(tenant)
            return redirect('shift_handover')
        elif action == 'end_shift' and current_shift:
            current_shift.ended_at = timezone.now()
            current_shift.handover_note = request.POST.get('handover_note', '').strip()
            current_shift.status = ShiftRecord.Status.CLOSED
            current_shift.save(update_fields=['ended_at', 'handover_note', 'status'])
            _try_export(tenant)
            return redirect('shift_handover')
        elif action == 'create_work_shift' and can_schedule:
            branch_id = request.POST.get('branch_id')
            raw_date = (request.POST.get('work_date') or '').strip()
            raw_start = (request.POST.get('start_time') or '').strip()
            raw_end = (request.POST.get('end_time') or '').strip()
            branch = Branch.objects.filter(id=branch_id, tenant=tenant).first()
            try:
                w_date = date.fromisoformat(raw_date)
                s_time = time.fromisoformat(raw_start)
                e_time = time.fromisoformat(raw_end)
            except ValueError:
                w_date = s_time = e_time = None
            if not branch or not w_date or not s_time or not e_time:
                shift_error = 'Vui lòng nhập đầy đủ chi nhánh, ngày và giờ ca.'
            elif s_time >= e_time:
                shift_error = 'Giờ bắt đầu ca phải nhỏ hơn giờ kết thúc ca.'
            else:
                try:
                    WorkShift.objects.create(
                        tenant=tenant,
                        branch=branch,
                        work_date=w_date,
                        start_time=s_time,
                        end_time=e_time,
                    )
                    _try_export(tenant)
                    return redirect('shift_handover')
                except IntegrityError:
                    shift_error = 'Ca làm việc với giờ bắt đầu này đã tồn tại tại chi nhánh.'
        elif action == 'assign_shift_employee' and can_schedule:
            ws = WorkShift.objects.filter(id=request.POST.get('shift_id'), tenant=tenant).first()
            emp = Employee.objects.filter(id=request.POST.get('employee_id'), tenant=tenant).first()
            if ws and emp:
                # R6: Employee must belong to the shift's branch
                if emp.branch_id != ws.branch_id:
                    shift_error = f'Vi phạm R6: Nhân viên {emp.user.phone_number} không thuộc chi nhánh {ws.branch.name}.'
                else:
                    ws.employees.add(emp)
                    _try_export(tenant)
                    return redirect('shift_handover')
        elif action == 'remove_shift_employee' and can_schedule:
            ws = WorkShift.objects.filter(id=request.POST.get('shift_id'), tenant=tenant).first()
            emp = Employee.objects.filter(id=request.POST.get('employee_id'), tenant=tenant).first()
            if ws and emp:
                ws.employees.remove(emp)
                _try_export(tenant)
                return redirect('shift_handover')

    shifts = ShiftRecord.objects.filter(tenant=tenant).select_related('user', 'branch')[:30]
    work_shifts = WorkShift.objects.filter(tenant=tenant).select_related('branch').prefetch_related('employees__user')[:30]
    branches = Branch.objects.filter(tenant=tenant)
    branch_employees = Employee.objects.filter(tenant=tenant, is_active=True).select_related('user', 'branch')
    context = {
        'current_shift': current_shift,
        'shifts': shifts,
        'work_shifts': work_shifts,
        'branches': branches,
        'branch_employees': branch_employees,
        'can_schedule': can_schedule,
        'shift_error': shift_error,
        'today': timezone.localdate(),
    }
    return render(request, 'admin/shifts.html', context)

@login_required(login_url='login')
def delete_table(request, table_id):
    from apps.branches.models import Table
    if request.method == 'POST':
        # SEC-005: Enforce tenant ownership before deleting
        Table.objects.filter(id=table_id, tenant=getattr(request, 'tenant', None)).delete()
        _try_export(getattr(request, 'tenant', None))
    return redirect('admin_dashboard')

@login_required(login_url='login')
def staff_management(request):
    from apps.accounts.models import User
    from apps.branches.models import Employee, Branch, Table
    from django.db import IntegrityError
    from django.http import HttpResponseForbidden
    
    tenant = request.tenant
    user_role = request.user.role

    # Only TENANT_OWNER and BRANCH_MANAGER can access staff management
    if user_role not in ('TENANT_OWNER', 'BRANCH_MANAGER'):
        return HttpResponseForbidden(
            '<h1>403 Forbidden</h1><p>Bạn không có quyền quản lý nhân viên.</p>'
        )

    staff_error = ''

    if request.method == 'POST':
        action = request.POST.get('action', 'add_staff')

        if action == 'toggle_status':
            emp = Employee.objects.filter(id=request.POST.get('employee_id'), tenant=tenant).first()
            if emp:
                emp.is_active = not emp.is_active
                emp.save(update_fields=['is_active'])
                _try_export(tenant)
            return redirect('staff_management')

        if action == 'assign_tables':
            emp = Employee.objects.filter(id=request.POST.get('employee_id'), tenant=tenant).first()
            table_ids = request.POST.getlist('table_ids')
            if emp:
                selected_tables = list(Table.objects.filter(id__in=table_ids, tenant=tenant))
                # R2: Employee can only be assigned tables in their own branch
                if emp.branch_id and any(t.branch_id != emp.branch_id for t in selected_tables):
                    staff_error = f'Vi phạm R2: Nhân viên {emp.user.phone_number} chỉ được phân công bàn thuộc chi nhánh {emp.branch.name}.'
                else:
                    emp.assigned_tables.set(selected_tables)
                    _try_export(tenant)
                    return redirect('staff_management')

        if action == 'add_staff':
            phone = (request.POST.get('phone_number') or '').strip()
            password = request.POST.get('password') or ''
            first_name = (request.POST.get('first_name') or '').strip()
            last_name = (request.POST.get('last_name') or '').strip()
            email = (request.POST.get('email') or '').strip()
            languages = (request.POST.get('languages') or 'Tiếng Việt').strip()
            branch_id = request.POST.get('branch_id')
            supervisor_id = request.POST.get('supervisor_id')

            # SEC-011: Whitelist allowed roles — prevent mass assignment of SUPER_ADMIN/TENANT_OWNER
            if user_role == 'TENANT_OWNER':
                ALLOWED_STAFF_ROLES = {'STAFF', 'KITCHEN_STAFF', 'BRANCH_MANAGER', 'CASHIER'}
            else:  # BRANCH_MANAGER
                ALLOWED_STAFF_ROLES = {'STAFF', 'KITCHEN_STAFF', 'CASHIER'}

            requested_role = request.POST.get('role', 'STAFF')
            role = requested_role if requested_role in ALLOWED_STAFF_ROLES else 'STAFF'

            branch = Branch.objects.filter(id=branch_id, tenant=tenant).first() if branch_id else None
            supervisor = Employee.objects.select_related('user').filter(id=supervisor_id, tenant=tenant).first() if supervisor_id else None

            # R1: Supervisor must be Manager and work in the same branch
            if supervisor:
                if supervisor.user.role != User.Role.BRANCH_MANAGER or (branch and supervisor.branch_id != branch.id):
                    staff_error = 'Vi phạm R1: Người giám sát phải có vai trò Quản lý chi nhánh và làm cùng chi nhánh với nhân viên.'

            if not staff_error and phone and password and tenant:
                try:
                    user = User.objects.create_user(
                        phone_number=phone,
                        password=password,
                        role=role,
                        first_name=first_name,
                        last_name=last_name,
                        email=email,
                    )
                    Employee.objects.create(
                        tenant=tenant,
                        user=user,
                        branch=branch,
                        supervisor=supervisor,
                        languages=languages or 'Tiếng Việt',
                    )
                except IntegrityError:
                    staff_error = f'Số điện thoại {phone} đã tồn tại trong hệ thống.'
                else:
                    _try_export(tenant)
                    return redirect('staff_management')

    employees = Employee.objects.select_related('user', 'branch', 'supervisor__user').prefetch_related('assigned_tables')
    if tenant:
        employees = employees.filter(tenant=tenant)
        
    branches = Branch.objects.filter(tenant=tenant) if tenant else Branch.objects.all()
    managers = Employee.objects.filter(tenant=tenant, user__role=User.Role.BRANCH_MANAGER, is_active=True).select_related('user', 'branch') if tenant else Employee.objects.none()
    tables = Table.objects.filter(tenant=tenant).select_related('branch').order_by('branch__name', 'name') if tenant else Table.objects.none()

    if user_role == 'TENANT_OWNER':
        roles = [
            ('STAFF', 'Nhân viên phục vụ'),
            ('KITCHEN_STAFF', 'Nhân viên bếp'),
            ('BRANCH_MANAGER', 'Quản lý chi nhánh'),
            ('CASHIER', 'Thu ngân')
        ]
    else:  # BRANCH_MANAGER
        roles = [
            ('STAFF', 'Nhân viên phục vụ'),
            ('KITCHEN_STAFF', 'Nhân viên bếp'),
            ('CASHIER', 'Thu ngân')
        ]
    
    context = {
        'employees': employees,
        'branches': branches,
        'managers': managers,
        'tables': tables,
        'roles': roles,
        'staff_error': staff_error,
    }
    return render(request, 'admin/staff.html', context)

@login_required(login_url='login')
def customer_management(request):
    from django.db.models import Count, Q, Sum
    from apps.accounts.models import CustomerMembership, MembershipTier, User
    from apps.orders.models import Order

    tenant = getattr(request, 'tenant', None)
    if not tenant:
        return redirect('admin_dashboard')

    error_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'create_customer':
            phone = (request.POST.get('phone_number') or '').strip()
            first_name = (request.POST.get('first_name') or '').strip()
            last_name = (request.POST.get('last_name') or '').strip()
            if not phone:
                error_message = 'Vui lòng nhập số điện thoại khách hàng.'
            else:
                user = User.objects.filter(phone_number=phone).first()
                if not user:
                    user = User.objects.create_user(
                        phone_number=phone,
                        password=None,
                        role=User.Role.CUSTOMER,
                        first_name=first_name,
                        last_name=last_name,
                    )
                CustomerMembership.objects.get_or_create(tenant=tenant, user=user)
                return redirect('customer_management')
        elif action == 'adjust_points':
            membership_id = request.POST.get('membership_id')
            raw_delta = (request.POST.get('delta_points') or '').strip()
            membership = CustomerMembership.objects.filter(id=membership_id, tenant=tenant).first()
            try:
                delta = int(raw_delta)
            except ValueError:
                delta = None
            if membership and delta is not None:
                membership.points = max(0, int(membership.points or 0) + delta)
                membership.save()
                return redirect('customer_management')
            error_message = 'Số điểm điều chỉnh không hợp lệ.'

    keyword = (request.GET.get('q') or '').strip()
    tier_filter = (request.GET.get('tier') or '').strip()

    memberships = CustomerMembership.objects.filter(tenant=tenant).select_related('user').order_by('-points', '-updated_at')
    if keyword:
        memberships = memberships.filter(
            Q(user__phone_number__icontains=keyword)
            | Q(user__first_name__icontains=keyword)
            | Q(user__last_name__icontains=keyword)
        )
    if tier_filter:
        memberships = memberships.filter(tier=tier_filter)

    order_stats = {
        row['user_id']: row
        for row in Order.objects.filter(tenant=tenant, is_paid=True, user__isnull=False)
        .values('user_id')
        .annotate(paid_count=Count('id'), total_spent=Sum('final_amount'))
    }
    customer_rows = []
    for m in memberships:
        st = order_stats.get(m.user_id, {})
        customer_rows.append({
            'membership': m,
            'paid_count': st.get('paid_count', 0),
            'total_spent': st.get('total_spent') or 0,
        })

    context = {
        'customer_rows': customer_rows,
        'tier_choices': MembershipTier.choices,
        'keyword': keyword,
        'tier_filter': tier_filter,
        'error_message': error_message,
    }
    return render(request, 'admin/customers.html', context)


@login_required(login_url='login')
def menu_management(request):
    from decimal import Decimal, InvalidOperation
    from django.urls import reverse
    from apps.catalog.models import Category, Product, ProductOption, ProductVariant
    tenant = request.tenant
    
    if request.method == 'POST':
        action = request.POST.get('action')
        open_variants_pid = None
        
        if action == 'add_category':
            name = request.POST.get('category_name')
            if name and tenant:
                from django.db.models import Max
                next_order = (Category.objects.filter(tenant=tenant).aggregate(m=Max('sort_order'))['m'] or -1) + 1
                Category.objects.create(
                    tenant=tenant,
                    name=name,
                    sort_order=next_order,
                )
        elif action == 'add_product':
            name = request.POST.get('product_name')
            price = request.POST.get('base_price')
            category_id = request.POST.get('category_id')
            image = request.FILES.get('image')
            
            if name and price and tenant:
                from django.db.models import Max
                category = Category.objects.filter(id=category_id, tenant=tenant).first() if category_id else None
                next_order = (Product.objects.filter(tenant=tenant, category=category).aggregate(m=Max('sort_order'))['m'] or -1) + 1
                Product.objects.create(
                    tenant=tenant,
                    name=name,
                    base_price=price,
                    category=category,
                    image=image,
                    sort_order=next_order,
                )
        elif action == 'toggle_availability':
            product_id = request.POST.get('product_id')
            if product_id and tenant:
                prod = Product.objects.filter(id=product_id, tenant=tenant).first()
                if prod:
                    prod.is_available = not prod.is_available
                    prod.save(update_fields=['is_available'])
        elif action == 'edit_product':
            product_id = request.POST.get('product_id')
            prod = Product.objects.filter(id=product_id, tenant=tenant).first() if product_id and tenant else None
            if prod:
                name = (request.POST.get('product_name') or '').strip()
                raw_price = (request.POST.get('base_price') or '').strip()
                category_id = request.POST.get('category_id')
                image = request.FILES.get('image')
                if name:
                    prod.name = name
                if raw_price:
                    try:
                        prod.base_price = Decimal(raw_price)
                    except InvalidOperation:
                        pass
                if category_id:
                    cat = Category.objects.filter(id=category_id, tenant=tenant).first()
                    if cat:
                        prod.category = cat
                if image:
                    prod.image = image
                prod.is_recommended = request.POST.get('is_recommended') == 'on'
                prod.save()
        elif action == 'add_option':
            product_id = request.POST.get('product_id')
            option_name = (request.POST.get('option_name') or '').strip()
            is_required = request.POST.get('is_required') == 'on'
            allow_multiple = request.POST.get('allow_multiple') == 'on'
            if product_id and option_name and tenant:
                product = Product.objects.filter(id=product_id, tenant=tenant).first()
                if product:
                    ProductOption.objects.create(
                        tenant=tenant,
                        product=product,
                        name=option_name,
                        is_required=is_required,
                        allow_multiple=allow_multiple,
                    )
                    open_variants_pid = str(product.id)
        elif action == 'delete_option':
            option_id = request.POST.get('option_id')
            if option_id and tenant:
                opt = ProductOption.objects.filter(id=option_id, tenant=tenant).first()
                if opt:
                    open_variants_pid = str(opt.product_id)
                    ProductOption.objects.filter(id=opt.id, tenant=tenant).delete()
        elif action == 'add_variant':
            option_id = request.POST.get('option_id')
            variant_name = (request.POST.get('variant_name') or '').strip()
            raw_adj = (request.POST.get('price_adjustment') or '0').strip()
            try:
                price_adj = Decimal(raw_adj)
            except InvalidOperation:
                price_adj = Decimal('0')
            if option_id and variant_name and tenant:
                opt = ProductOption.objects.filter(id=option_id, tenant=tenant).first()
                if opt:
                    ProductVariant.objects.create(
                        tenant=tenant,
                        option=opt,
                        name=variant_name,
                        price_adjustment=price_adj,
                    )
                    open_variants_pid = str(opt.product_id)
        elif action == 'delete_variant':
            variant_id = request.POST.get('variant_id')
            if variant_id and tenant:
                var = ProductVariant.objects.select_related('option').filter(id=variant_id, tenant=tenant).first()
                if var:
                    open_variants_pid = str(var.option.product_id)
                    ProductVariant.objects.filter(id=var.id, tenant=tenant).delete()

        _try_export(tenant)
        if open_variants_pid:
            return redirect(f"{reverse('menu_management')}?open_variants={open_variants_pid}")
        return redirect('menu_management')

    categories = Category.objects.filter(is_active=True)
    products = Product.objects.filter(is_active=True).select_related('category').prefetch_related('options__variants')
    
    if tenant:
        categories = categories.filter(tenant=tenant)
        products = products.filter(tenant=tenant)

    categories = categories.order_by('sort_order', 'name')
    products = products.order_by('category__sort_order', 'category__name', 'sort_order', 'name')
        
    context = {
        'categories': categories,
        'products': products,
        'open_variants': request.GET.get('open_variants', ''),
    }
    return render(request, 'admin/menu.html', context)

@login_required(login_url='login')
@require_POST
def reorder_menu(request):
    import json
    from django.db import transaction
    from apps.catalog.models import Category, Product

    tenant = getattr(request, 'tenant', None)
    if not tenant:
        return JsonResponse({'success': False, 'error': 'Không xác định được cửa hàng.'}, status=400)

    try:
        payload = json.loads(request.body.decode('utf-8'))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({'success': False, 'error': 'Dữ liệu không hợp lệ.'}, status=400)

    item_type = payload.get('type')
    ordered_ids = payload.get('ordered_ids')
    if item_type not in ('category', 'product') or not isinstance(ordered_ids, list):
        return JsonResponse({'success': False, 'error': 'Tham số sắp xếp không hợp lệ.'}, status=400)

    model_cls = Category if item_type == 'category' else Product
    with transaction.atomic():
        for idx, raw_id in enumerate(ordered_ids):
            try:
                model_cls.objects.filter(id=raw_id, tenant=tenant).update(sort_order=idx)
            except (ValueError, ValidationError):
                continue

    _try_export(tenant)
    return JsonResponse({'success': True})


@login_required(login_url='login')
def promotion_management(request):
    from datetime import date
    from decimal import Decimal, InvalidOperation
    from django.db import IntegrityError, transaction
    from django.utils import timezone
    from apps.accounts.models import MembershipTier
    from apps.branches.models import Branch
    from apps.promotions.models import Promotion, PromotionRank

    tenant = getattr(request, 'tenant', None)
    error_message = ''

    if request.method == 'POST' and tenant:
        action = request.POST.get('action')

        if action == 'add_promotion':
            code = (request.POST.get('code') or '').strip().upper()
            name = (request.POST.get('name') or '').strip()
            condition = (request.POST.get('condition') or '').strip()
            raw_start = (request.POST.get('start_date') or '').strip()
            raw_end = (request.POST.get('end_date') or '').strip()
            branch_ids = request.POST.getlist('branch_ids')

            try:
                start_date = date.fromisoformat(raw_start)
                end_date = date.fromisoformat(raw_end)
            except ValueError:
                start_date = end_date = None

            if not code or not name or not start_date or not end_date:
                error_message = 'Vui lòng nhập đầy đủ mã, tên CTKM và ngày bắt đầu/kết thúc.'
            elif start_date > end_date:
                error_message = 'Ngày bắt đầu phải nhỏ hơn hoặc bằng ngày kết thúc.'
            else:
                tier_rows = []
                for tier_val, _ in MembershipTier.choices:
                    if request.POST.get(f'tier_enabled_{tier_val}') == 'on':
                        try:
                            disc = Decimal((request.POST.get(f'tier_discount_{tier_val}') or '0').strip())
                        except InvalidOperation:
                            disc = Decimal('0')
                        try:
                            max_disc = Decimal((request.POST.get(f'tier_max_{tier_val}') or '0').strip())
                        except InvalidOperation:
                            max_disc = Decimal('0')
                        try:
                            bonus = max(0, int((request.POST.get(f'tier_bonus_{tier_val}') or '0').strip()))
                        except ValueError:
                            bonus = 0
                        if disc > 0 or bonus > 0:
                            tier_rows.append((tier_val, min(Decimal('100'), max(Decimal('0'), disc)), max(Decimal('0'), max_disc), bonus))

                if not tier_rows:
                    error_message = 'Vui lòng chọn ít nhất 1 hạng thành viên và nhập % giảm hoặc điểm thưởng > 0.'
                else:
                    try:
                        with transaction.atomic():
                            promo = Promotion.objects.create(
                                tenant=tenant,
                                code=code,
                                name=name,
                                condition=condition,
                                start_date=start_date,
                                end_date=end_date,
                                is_active=True,
                            )
                            if branch_ids:
                                valid_branches = Branch.objects.filter(tenant=tenant, id__in=branch_ids)
                                promo.branches.set(valid_branches)
                            for tier_val, disc, max_disc, bonus in tier_rows:
                                PromotionRank.objects.create(
                                    tenant=tenant,
                                    promotion=promo,
                                    tier=tier_val,
                                    discount_percent=disc,
                                    max_discount=max_disc,
                                    bonus_points=bonus,
                                )
                        _try_export(tenant)
                        return redirect('promotion_management')
                    except IntegrityError:
                        error_message = f'Mã khuyến mãi "{code}" đã tồn tại.'

        elif action == 'toggle_promotion':
            promo_id = request.POST.get('promotion_id')
            promo = Promotion.objects.filter(id=promo_id, tenant=tenant).first()
            if promo:
                promo.is_active = not promo.is_active
                promo.save(update_fields=['is_active'])
                _try_export(tenant)
            return redirect('promotion_management')

        elif action == 'delete_promotion':
            promo_id = request.POST.get('promotion_id')
            Promotion.objects.filter(id=promo_id, tenant=tenant).delete()
            _try_export(tenant)
            return redirect('promotion_management')

    promotions = (
        Promotion.objects.filter(tenant=tenant)
        .prefetch_related('branches', 'rank_benefits')
        .order_by('-created_at')
        if tenant else Promotion.objects.none()
    )
    branches = Branch.objects.filter(tenant=tenant) if tenant else Branch.objects.none()
    today = timezone.localdate()

    context = {
        'promotions': promotions,
        'branches': branches,
        'tiers': MembershipTier.choices,
        'today': today,
        'error_message': error_message,
    }
    return render(request, 'admin/promotions.html', context)

@login_required(login_url='login')
def delete_category(request, category_id):
    from apps.catalog.models import Category
    if request.method == 'POST':
        Category.objects.filter(id=category_id, tenant=request.tenant).delete()
        _try_export(getattr(request, 'tenant', None))
    return redirect('menu_management')

@login_required(login_url='login')
def delete_product(request, product_id):
    from apps.catalog.models import Product
    if request.method == 'POST':
        Product.objects.filter(id=product_id, tenant=request.tenant).delete()
        _try_export(getattr(request, 'tenant', None))
    return redirect('menu_management')


@login_required(login_url='login')
def order_management(request):
    from apps.orders.models import Order

    tenant = request.tenant
    status_filter = request.GET.get('status', '')

    orders = Order.objects.filter(tenant=tenant).select_related(
        'table', 'branch'
    ).prefetch_related('items__product').order_by('-created_at') if tenant else Order.objects.none()

    if status_filter:
        orders = orders.filter(status=status_filter)

    status_choices = [
        ('', 'Tất cả'),
        ('PENDING', 'Chờ xác nhận'),
        ('CONFIRMED', 'Đã xác nhận'),
        ('COOKING', 'Đang chế biến'),
        ('SERVING', 'Đang phục vụ'),
        ('COMPLETED', 'Hoàn thành'),
        ('CANCELLED', 'Đã huỷ'),
    ]

    context = {
        'orders': orders,
        'status_filter': status_filter,
        'status_choices': status_choices,
    }
    return render(request, 'admin/orders.html', context)


@login_required(login_url='login')
def update_order_status(request, order_id):
    from django.db import transaction
    from apps.accounts.services import LoyaltyService
    from apps.orders.models import Order
    from django.http import JsonResponse

    if request.method == 'POST':
        tenant = request.tenant
        new_status = request.POST.get('status')
        valid_statuses = [s for s, _ in Order.Status.choices]

        if new_status not in valid_statuses:
            return JsonResponse({'error': 'Invalid status'}, status=400)

        with transaction.atomic():
            order = Order.objects.select_for_update().filter(id=order_id, tenant=tenant).first()
            if not order:
                return JsonResponse({'error': 'Order not found'}, status=404)

            order.status = new_status
            order.save(update_fields=['status'])

        _try_export(tenant)
        return JsonResponse({'success': True, 'status': new_status})

    return JsonResponse({'error': 'Method not allowed'}, status=405)


# ─── Platform Admin Views (SUPER_ADMIN only) ───────────────────────────

from functools import wraps
from django.http import HttpResponseForbidden as Forbidden403

def superadmin_required(view_func):
    """Decorator that restricts access to SUPER_ADMIN users only."""
    @wraps(view_func)
    @login_required(login_url='login')
    def wrapper(request, *args, **kwargs):
        if request.user.role != 'SUPER_ADMIN':
            return Forbidden403('<h1>403</h1><p>Chỉ Super Admin mới có quyền truy cập.</p>')
        return view_func(request, *args, **kwargs)
    return wrapper


@superadmin_required
def platform_dashboard(request):
    """Platform-level dashboard: list all tenants with stats."""
    from apps.tenants.models import Tenant
    from apps.orders.models import Order
    from apps.branches.models import Table, Branch
    from apps.accounts.models import User
    from django.utils import timezone
    from decimal import Decimal

    tenants = Tenant.objects.filter(is_deleted=False).select_related('owner').order_by('-created_at')
    today = timezone.now().date()

    # Platform-wide stats
    total_tenants = tenants.count()
    active_tenants = tenants.filter(is_active=True).count()
    orders_today = Order.objects.filter(created_at__date=today)
    total_orders_today = orders_today.count()
    total_revenue_today = sum(o.final_amount for o in orders_today.filter(status='COMPLETED')) or Decimal('0')

    # Per-tenant stats
    tenant_data = []
    for tenant in tenants:
        table_count = Table.objects.filter(tenant=tenant, is_deleted=False).count()
        branch_count = Branch.objects.filter(tenant=tenant, is_deleted=False).count()
        tenant_orders = Order.objects.filter(tenant=tenant, created_at__date=today)
        tenant_revenue = sum(o.final_amount for o in tenant_orders.filter(status='COMPLETED')) or Decimal('0')
        tenant_data.append({
            'tenant': tenant,
            'table_count': table_count,
            'branch_count': branch_count,
            'orders_today': tenant_orders.count(),
            'revenue_today': tenant_revenue,
        })

    context = {
        'total_tenants': total_tenants,
        'active_tenants': active_tenants,
        'total_orders_today': total_orders_today,
        'total_revenue_today': total_revenue_today,
        'tenant_data': tenant_data,
    }
    return render(request, 'platform/dashboard.html', context)


@superadmin_required
def platform_tenant_create(request):
    """Create a new tenant with owner account."""
    from apps.tenants.models import Tenant
    from apps.accounts.models import User
    from apps.branches.models import Restaurant, Branch
    from django.db import IntegrityError

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        subdomain = request.POST.get('subdomain', '').strip().lower()
        owner_phone = request.POST.get('owner_phone', '').strip()
        owner_password = request.POST.get('owner_password', '').strip()

        errors = []
        if not name:
            errors.append('Tên cửa hàng không được để trống.')
        if not subdomain:
            errors.append('Subdomain không được để trống.')
        if not owner_phone:
            errors.append('SĐT chủ cửa hàng không được để trống.')
        if not owner_password:
            errors.append('Mật khẩu không được để trống.')
        if Tenant.objects.filter(subdomain=subdomain).exists():
            errors.append(f'Subdomain "{subdomain}" đã tồn tại.')

        if errors:
            return render(request, 'platform/dashboard.html', {
                'errors': errors,
                'form_data': request.POST,
            })

        try:
            # Create or get owner
            owner, created = User.objects.get_or_create(
                phone_number=owner_phone,
                defaults={'role': 'TENANT_OWNER'}
            )
            if created:
                owner.set_password(owner_password)
                owner.save()
            elif owner.role == 'CUSTOMER':
                owner.role = 'TENANT_OWNER'
                owner.save()

            tenant = Tenant.objects.create(
                name=name,
                subdomain=subdomain,
                owner=owner,
            )

            # Auto-create restaurant + default branch
            rest = Restaurant.objects.create(tenant=tenant, name=name)
            Branch.objects.create(
                tenant=tenant,
                restaurant=rest,
                name='Chi nhánh chính',
                address='',
            )

        except IntegrityError as e:
            return render(request, 'platform/dashboard.html', {
                'errors': [f'Lỗi tạo cửa hàng: {e}'],
                'form_data': request.POST,
            })

        return redirect('platform_dashboard')

    return redirect('platform_dashboard')


@superadmin_required
@require_POST
def platform_tenant_toggle(request, tenant_id):
    """Toggle tenant active/inactive status."""
    from apps.tenants.models import Tenant

    tenant = Tenant.objects.filter(id=tenant_id, is_deleted=False).first()
    if tenant:
        tenant.is_active = not tenant.is_active
        tenant.save()
    return redirect('platform_dashboard')
