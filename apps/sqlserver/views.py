"""Django views backed directly by MS SQL Server (RestaurantChainDB - BTL2)."""
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
import io

from django.core.paginator import Paginator
from django.http import HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST
from openpyxl import Workbook

from apps.sqlserver import services
from apps.sqlserver.db import SQLBusinessError


def _parse_optional_int(value: str | None) -> int | None:
    raw = (value or '').strip()
    if not raw:
        return None
    try:
        return int(raw)
    except ValueError:
        return None


def _parse_optional_decimal(value: str | None) -> Decimal | None:
    raw = (value or '').strip()
    if not raw:
        return None
    return Decimal(raw)


# ---------------------------------------------------------------------------
# Screen 3.3: Dashboard Revenue, Near-Next-Rank & Order Discount
# ---------------------------------------------------------------------------

def sql_dashboard(request):
    from_date_str = (request.GET.get('from_date') or '2020-01-01').strip()
    to_date_str = (request.GET.get('to_date') or date.today().isoformat()).strip()
    city = (request.GET.get('city') or '').strip()
    min_rev_raw = (request.GET.get('min_revenue') or '0').strip()
    max_pts_raw = (request.GET.get('max_points_needed') or '50').strip()
    check_order_raw = (request.GET.get('order_id') or '').strip()

    error_message = ''
    try:
        date.fromisoformat(from_date_str)
        date.fromisoformat(to_date_str)
    except ValueError:
        error_message = 'Định dạng ngày không hợp lệ (YYYY-MM-DD).'
        from_date_str = '2020-01-01'
        to_date_str = date.today().isoformat()

    try:
        min_revenue = Decimal(min_rev_raw or '0')
        if min_revenue < 0:
            raise ValueError
    except (InvalidOperation, ValueError):
        error_message = 'Doanh thu tối thiểu phải là số không âm.'
        min_revenue = Decimal('0')

    try:
        max_points_needed = int(max_pts_raw or '50')
    except ValueError:
        error_message = 'Ngưỡng điểm còn thiếu phải là số nguyên.'
        max_points_needed = 50

    revenue_rows = []
    near_rank_rows = []
    cities = []
    discount_lookup = None

    try:
        cities = services.list_cities()
        revenue_rows = services.get_revenue_by_branch(
            from_date=from_date_str,
            to_date=to_date_str,
            city=city or None,
            min_revenue=min_revenue,
        )
        near_rank_rows = services.get_customers_near_next_rank(max_points_needed)
        if check_order_raw:
            oid = _parse_optional_int(check_order_raw)
            if oid is not None:
                discount_lookup = {
                    'order_id': oid,
                    'discount_amount': services.calc_order_discount(oid),
                }
            else:
                error_message = 'Mã đơn hàng tra cứu phải là số nguyên.'
    except SQLBusinessError as exc:
        error_message = exc.message

    total_revenue = sum((Decimal(str(r['total_revenue'] or 0)) for r in revenue_rows), Decimal('0'))
    total_orders = sum((int(r['order_count'] or 0) for r in revenue_rows))
    total_sessions = sum((int(r['session_count'] or 0) for r in revenue_rows))
    overall_avg = (total_revenue / total_orders).quantize(Decimal('1')) if total_orders > 0 else Decimal('0')

    chart_labels = [r['branch_name'] for r in revenue_rows]
    chart_revenues = [float(r['total_revenue'] or 0) for r in revenue_rows]
    chart_orders = [int(r['order_count'] or 0) for r in revenue_rows]

    context = {
        'active': 'dashboard',
        'from_date': from_date_str,
        'to_date': to_date_str,
        'city': city,
        'min_revenue': min_rev_raw,
        'max_points_needed': max_points_needed,
        'check_order_id': check_order_raw,
        'discount_lookup': discount_lookup,
        'cities': cities,
        'revenue_rows': revenue_rows,
        'near_rank_rows': near_rank_rows,
        'total_revenue': total_revenue,
        'total_orders': total_orders,
        'total_sessions': total_sessions,
        'overall_avg': overall_avg,
        'chart_labels': chart_labels,
        'chart_revenues': chart_revenues,
        'chart_orders': chart_orders,
        'error_message': error_message,
    }
    return render(request, 'sqlserver/dashboard.html', context)


# ---------------------------------------------------------------------------
# Screen 3.1: Menu Management (CRUD PRODUCT via sp_Product_*)
# ---------------------------------------------------------------------------

def sql_menu(request):
    error_message = ''
    success_message = ''
    detail_product = None

    if request.method == 'POST':
        action = request.POST.get('action', '')
        try:
            if action == 'insert':
                name = request.POST.get('name', '')
                raw_price = (request.POST.get('base_price') or '').strip()
                image = (request.POST.get('image') or '').strip() or None
                category_id = _parse_optional_int(request.POST.get('category_id'))
                try:
                    price = Decimal(raw_price) if raw_price else Decimal('0')
                except InvalidOperation:
                    raise SQLBusinessError('Giá bán phải là một số hợp lệ.')
                new_id = services.insert_product(name=name, base_price=price, image=image, category_id=category_id)
                success_message = f'Đã thêm món mới thành công (mã #{new_id}).'

            elif action == 'update':
                product_id = _parse_optional_int(request.POST.get('product_id'))
                name = request.POST.get('name', '')
                raw_price = (request.POST.get('base_price') or '').strip()
                image = (request.POST.get('image') or '').strip() or None
                if product_id is None:
                    raise SQLBusinessError('Mã món ăn không hợp lệ.')
                try:
                    price = Decimal(raw_price) if raw_price else Decimal('0')
                except InvalidOperation:
                    raise SQLBusinessError('Giá bán phải là một số hợp lệ.')
                services.update_product(product_id=product_id, name=name, base_price=price, image=image)
                success_message = f'Đã cập nhật món #{product_id} thành công.'

            elif action == 'delete':
                product_id = _parse_optional_int(request.POST.get('product_id'))
                if product_id is None:
                    raise SQLBusinessError('Mã món ăn không hợp lệ.')
                res = services.delete_product(product_id)
                success_message = f"[{res.get('delete_type', 'OK')}] {res.get('message', '')}"

            elif action == 'update_stock':
                product_id = _parse_optional_int(request.POST.get('product_id'))
                branch_id = _parse_optional_int(request.POST.get('branch_id'))
                stock = _parse_optional_int(request.POST.get('stock_available'))
                if product_id is None or branch_id is None or stock is None or stock < 0:
                    raise SQLBusinessError('Số lượng tồn kho phải là số nguyên không âm.')
                services.upsert_branch_stock(branch_id=branch_id, product_id=product_id, stock_available=stock)
                success_message = f'Đã cập nhật tồn kho món #{product_id} tại chi nhánh #{branch_id}.'
        except SQLBusinessError as exc:
            error_message = exc.message

    keyword = (request.GET.get('q') or '').strip()
    sort_by = request.GET.get('sort_by', 'product_id')
    sort_dir = request.GET.get('sort_dir', 'ASC')
    detail_id = _parse_optional_int(request.GET.get('detail_id'))

    products = []
    categories = []
    branches = []
    try:
        products = services.list_products(keyword=keyword, sort_by=sort_by, sort_dir=sort_dir)
        categories = services.list_categories(only_available=False)
        branches = services.list_branches()
        if detail_id is not None:
            detail_product = services.get_product_detail(detail_id)
    except SQLBusinessError as exc:
        error_message = error_message or exc.message

    paginator = Paginator(products, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'active': 'menu',
        'page_obj': page_obj,
        'total_count': len(products),
        'categories': categories,
        'branches': branches,
        'keyword': keyword,
        'sort_by': sort_by,
        'sort_dir': sort_dir,
        'detail_product': detail_product,
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/menu.html', context)


# ---------------------------------------------------------------------------
# Screen 3.2: Advanced Product Search (sp_Product_Search + CSV / Excel)
# ---------------------------------------------------------------------------

def sql_menu_search(request):
    keyword = (request.GET.get('keyword') or '').strip()
    category_name = (request.GET.get('category_name') or '').strip()
    branch_id_raw = (request.GET.get('branch_id') or '').strip()
    min_price_raw = (request.GET.get('min_price') or '').strip()
    max_price_raw = (request.GET.get('max_price') or '').strip()
    sort_by = (request.GET.get('sort_by') or 'name').strip()
    sort_dir = (request.GET.get('sort_dir') or 'ASC').strip().upper()
    export_fmt = (request.GET.get('export') or '').strip().lower()

    error_message = ''
    branch_id = _parse_optional_int(branch_id_raw)
    min_price = None
    max_price = None

    try:
        if min_price_raw:
            min_price = _parse_optional_decimal(min_price_raw)
            if min_price is not None and min_price < 0:
                raise SQLBusinessError('Giá tối thiểu không được âm.')
        if max_price_raw:
            max_price = _parse_optional_decimal(max_price_raw)
            if max_price is not None and max_price < 0:
                raise SQLBusinessError('Giá tối đa không được âm.')
        if min_price is not None and max_price is not None and min_price > max_price:
            raise SQLBusinessError('Giá tối thiểu không được lớn hơn giá tối đa.')
    except InvalidOperation:
        error_message = 'Giá tối thiểu / tối đa phải là số hợp lệ.'
    except SQLBusinessError as exc:
        error_message = exc.message

    results = []
    categories = []
    branches = []
    try:
        categories = services.list_categories(only_available=True)
        branches = services.list_branches()
        if not error_message:
            results = services.search_products(
                keyword=keyword or None,
                category_name=category_name or None,
                branch_id=branch_id,
                min_price=min_price,
                max_price=max_price,
                sort_by=sort_by,
                sort_dir=sort_dir,
            )
    except SQLBusinessError as exc:
        error_message = exc.message

    if export_fmt == 'csv' and not error_message:
        resp = HttpResponse(content_type='text/csv; charset=utf-8-sig')
        resp['Content-Disposition'] = 'attachment; filename="membau_products_search.csv"'
        resp.write('\ufeff')
        writer = csv.writer(resp)
        writer.writerow(['Mã món', 'Tên món', 'Giá bán (VNĐ)', 'Danh mục', 'Tồn kho chi nhánh'])
        for r in results:
            writer.writerow([
                r['product_id'],
                r['product_name'],
                int(r['price'] or 0),
                r.get('categories') or '',
                r['stock_available'] if r.get('stock_available') is not None else 'Tất cả CN',
            ])
        return resp

    if export_fmt == 'xlsx' and not error_message:
        wb = Workbook()
        ws = wb.active
        ws.title = 'KetQuaTimKiem'
        ws.append(['Mã món', 'Tên món', 'Giá bán (VNĐ)', 'Danh mục', 'Tồn kho chi nhánh'])
        for r in results:
            ws.append([
                r['product_id'],
                r['product_name'],
                int(r['price'] or 0),
                r.get('categories') or '',
                r['stock_available'] if r.get('stock_available') is not None else 'Tất cả CN',
            ])
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        resp = HttpResponse(
            buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
        )
        resp['Content-Disposition'] = 'attachment; filename="membau_products_search.xlsx"'
        return resp

    paginator = Paginator(results, 8)
    page_obj = paginator.get_page(request.GET.get('page', 1))

    context = {
        'active': 'menu_search',
        'page_obj': page_obj,
        'total_count': len(results),
        'categories': categories,
        'branches': branches,
        'keyword': keyword,
        'category_name': category_name,
        'branch_id': branch_id_raw,
        'min_price': min_price_raw,
        'max_price': max_price_raw,
        'sort_by': sort_by,
        'sort_dir': sort_dir,
        'error_message': error_message,
    }
    return render(request, 'sqlserver/menu_search.html', context)


# ---------------------------------------------------------------------------
# Phase 6: Tables & Sessions, Orders, Staff & Shifts, QR Ordering
# ---------------------------------------------------------------------------

def sql_tables(request):
    error_message = ''
    success_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        try:
            if action == 'set_status':
                table_id = _parse_optional_int(request.POST.get('table_id'))
                status = request.POST.get('status', 'Available')
                if table_id:
                    services.update_table_status(table_id, status)
                    success_message = f'Đã cập nhật trạng thái bàn #{table_id} thành {status}.'
            elif action == 'open_session':
                table_id = _parse_optional_int(request.POST.get('table_id'))
                phone = (request.POST.get('customer_phone') or '').strip()
                customer_id = None
                if phone:
                    cust = services.get_or_register_customer(phone)
                    customer_id = cust['user_id']
                if table_id:
                    services.open_or_get_active_session(table_id, customer_id=customer_id)
                    success_message = f'Đã mở phiên ăn cho bàn #{table_id}.'
            elif action == 'close_session':
                session_id = _parse_optional_int(request.POST.get('session_id'))
                if session_id:
                    services.close_session(session_id, 'Completed')
                    success_message = f'Đã đóng phiên ăn #{session_id}.'
        except SQLBusinessError as exc:
            error_message = exc.message

    branch_id = _parse_optional_int(request.GET.get('branch_id'))
    branches = services.list_branches()
    tables = services.list_tables(branch_id=branch_id)
    context = {
        'active': 'tables',
        'branches': branches,
        'selected_branch_id': branch_id,
        'tables': tables,
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/tables.html', context)


def sql_orders(request):
    error_message = ''
    success_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        order_id = _parse_optional_int(request.POST.get('order_id'))
        try:
            if action == 'mark_paid' and order_id:
                services.update_order_status(order_id, 'Paid')
                success_message = f'Đơn #{order_id} đã chuyển Paid (Trigger 2.2.2 đã tự động cộng điểm khách hàng).'
            elif action == 'mark_cancelled' and order_id:
                services.update_order_status(order_id, 'Cancelled')
                success_message = f'Đã hủy đơn #{order_id}.'
        except SQLBusinessError as exc:
            error_message = exc.message

    status_filter = (request.GET.get('status') or '').strip()
    branch_id = _parse_optional_int(request.GET.get('branch_id'))
    orders = services.list_orders(status_filter=status_filter, branch_id=branch_id)
    branches = services.list_branches()

    context = {
        'active': 'orders',
        'orders': orders,
        'branches': branches,
        'status_filter': status_filter,
        'selected_branch_id': branch_id,
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/orders.html', context)


def sql_staff(request):
    error_message = ''
    success_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        try:
            if action == 'create_employee':
                services.create_employee(
                    first_name=request.POST.get('first_name', ''),
                    last_name=request.POST.get('last_name', ''),
                    phone=request.POST.get('phone', ''),
                    email=request.POST.get('email'),
                    role=request.POST.get('role', 'Staff'),
                    branch_id=int(request.POST.get('branch_id')),
                    supervisor_id=_parse_optional_int(request.POST.get('supervisor_id')),
                    password=request.POST.get('password'),
                )
                success_message = 'Đã thêm nhân viên vào SQL Server (Trigger R1 hợp lệ).'
            elif action == 'update_supervisor':
                uid = int(request.POST.get('user_id'))
                sup_id = _parse_optional_int(request.POST.get('supervisor_id'))
                services.update_employee_supervisor(uid, sup_id)
                success_message = f'Đã cập nhật người giám sát cho nhân viên #{uid}.'
            elif action == 'toggle_status':
                uid = int(request.POST.get('user_id'))
                services.toggle_employee_status(uid)
                success_message = f'Đã đổi trạng thái nhân viên #{uid}.'
            elif action == 'assign_table':
                uid = int(request.POST.get('user_id'))
                tid = int(request.POST.get('table_id'))
                services.assign_employee_table(uid, tid)
                success_message = f'Đã phân công bàn #{tid} cho nhân viên #{uid}.'
            elif action == 'remove_table':
                uid = int(request.POST.get('user_id'))
                tid = int(request.POST.get('table_id'))
                services.remove_employee_table(uid, tid)
                success_message = f'Đã gỡ bàn #{tid} khỏi nhân viên #{uid}.'
        except SQLBusinessError as exc:
            error_message = exc.message

    employees = services.list_employees()
    branches = services.list_branches()
    tables = services.list_tables()
    managers = [e for e in employees if e['role'] == 'Manager' and e['status'] == 'Active']

    context = {
        'active': 'staff',
        'employees': employees,
        'branches': branches,
        'tables': tables,
        'managers': managers,
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/staff.html', context)


def sql_shifts(request):
    error_message = ''
    success_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        try:
            if action == 'create_shift':
                services.create_shift(
                    branch_id=int(request.POST.get('branch_id')),
                    work_date=request.POST.get('work_date', ''),
                    start_time=request.POST.get('start_time', ''),
                    end_time=request.POST.get('end_time', ''),
                )
                success_message = 'Đã tạo ca làm việc mới.'
            elif action == 'assign_shift':
                services.assign_employee_shift(
                    user_id=int(request.POST.get('user_id')),
                    shift_id=int(request.POST.get('shift_id')),
                )
                success_message = 'Đã xếp nhân viên vào ca làm việc (Trigger R6 hợp lệ).'
            elif action == 'remove_shift':
                services.remove_employee_shift(
                    user_id=int(request.POST.get('user_id')),
                    shift_id=int(request.POST.get('shift_id')),
                )
                success_message = 'Đã gỡ nhân viên khỏi ca.'
        except SQLBusinessError as exc:
            error_message = exc.message

    shifts = services.list_shifts()
    branches = services.list_branches()
    employees = services.list_employees()

    context = {
        'active': 'shifts',
        'shifts': shifts,
        'branches': branches,
        'employees': employees,
        'today': date.today().isoformat(),
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/shifts.html', context)


def sql_customers(request):
    error_message = ''
    success_message = ''
    if request.method == 'POST':
        action = request.POST.get('action', '')
        try:
            if action == 'create_customer':
                phone = (request.POST.get('phone') or '').strip()
                first_name = (request.POST.get('first_name') or '').strip()
                last_name = (request.POST.get('last_name') or '').strip()
                email = (request.POST.get('email') or '').strip() or None
                password = (request.POST.get('password') or '').strip() or None
                if not phone:
                    raise SQLBusinessError('Vui lòng nhập số điện thoại khách hàng.')
                services.get_or_register_customer(
                    phone,
                    first_name=first_name or 'Khách',
                    last_name=last_name or 'Mới',
                    email=email,
                    password=password,
                )
                success_message = f'Đã lưu hồ sơ khách hàng SĐT {phone}.'
            elif action == 'adjust_points':
                uid = _parse_optional_int(request.POST.get('user_id'))
                delta = _parse_optional_int(request.POST.get('delta_points'))
                if uid is None or delta is None:
                    raise SQLBusinessError('Số điểm điều chỉnh phải là số nguyên.')
                services.adjust_customer_points(uid, delta)
                success_message = f'Đã cập nhật điểm tích lũy cho khách #{uid}.'
        except SQLBusinessError as exc:
            error_message = exc.message

    keyword = (request.GET.get('q') or '').strip()
    rank_id = _parse_optional_int(request.GET.get('rank_id'))
    customers = []
    ranks = []
    try:
        ranks = services.list_ranks()
        customers = services.list_customers(keyword=keyword, rank_id=rank_id)
    except SQLBusinessError as exc:
        error_message = error_message or exc.message

    context = {
        'active': 'customers',
        'customers': customers,
        'ranks': ranks,
        'keyword': keyword,
        'selected_rank_id': rank_id,
        'error_message': error_message,
        'success_message': success_message,
    }
    return render(request, 'sqlserver/customers.html', context)


# ---------------------------------------------------------------------------
# Phase 6: QR Customer Ordering (RestaurantChainDB)
# ---------------------------------------------------------------------------

def sql_qr_landing(request):
    qrcode = (request.GET.get('qrcode') or '').strip()
    table_id = _parse_optional_int(request.GET.get('table_id'))
    table = services.get_table_by_qr_or_id(qrcode=qrcode or None, table_id=table_id)
    if not table:
        return HttpResponse('Không tìm thấy bàn trong RestaurantChainDB.', status=404)

    customer_phone = request.session.get('sql_customer_phone')
    customer = services.get_customer_by_phone(customer_phone) if customer_phone else None

    categories, products = services.get_qr_menu_for_branch(table['branch_id'])
    promotions = services.list_promotions_for_branch(
        branch_id=table['branch_id'],
        rank_id=customer['rank_id'] if customer else None,
    )
    active_session = services.get_active_session(table['table_id'])
    session_orders = services.get_orders_for_session(active_session['session_id']) if active_session else []

    all_tables = services.list_tables()
    context = {
        'table': table,
        'all_tables': all_tables,
        'customer': customer,
        'categories': categories,
        'products': products,
        'promotions': promotions,
        'active_session': active_session,
        'session_orders': session_orders,
    }
    return render(request, 'sqlserver/qr_landing.html', context)


@require_POST
def sql_qr_auth(request):
    action = request.POST.get('action', 'login')
    qrcode = request.POST.get('qrcode', 'QR-CN1-B01')
    if action == 'logout':
        request.session.pop('sql_customer_phone', None)
    else:
        phone = (request.POST.get('phone') or '').strip()
        first_name = (request.POST.get('first_name') or '').strip()
        last_name = (request.POST.get('last_name') or '').strip()
        if phone:
            cust = services.get_or_register_customer(phone, first_name=first_name or 'Khách', last_name=last_name or 'Mới')
            request.session['sql_customer_phone'] = cust['phone']
    return redirect(f"/sql/qr/?qrcode={qrcode}")


@require_POST
def sql_qr_order_submit(request):
    import json
    try:
        payload = json.loads(request.body.decode('utf-8'))
    except Exception:
        return JsonResponse({'error': 'Dữ liệu JSON không hợp lệ.'}, status=400)

    table_id = _parse_optional_int(str(payload.get('table_id', '')))
    promotion_id = _parse_optional_int(str(payload.get('promotion_id', '')))
    items = payload.get('items') or []
    if not table_id or not items:
        return JsonResponse({'error': 'Vui lòng chọn ít nhất 1 món ăn.'}, status=400)

    customer_phone = request.session.get('sql_customer_phone')
    customer = services.get_customer_by_phone(customer_phone) if customer_phone else None
    customer_id = customer['user_id'] if customer else None

    try:
        res = services.create_order_with_items(
            table_id=table_id,
            items=items,
            customer_id=customer_id,
            promotion_id=promotion_id,
        )
        return JsonResponse({
            'success': True,
            'order_id': res['order']['order_id'],
            'total_amount': float(res['order']['total_amount']),
            'discount_amount': float(res['discount_amount']),
        })
    except SQLBusinessError as exc:
        return JsonResponse({'error': exc.message}, status=400)
