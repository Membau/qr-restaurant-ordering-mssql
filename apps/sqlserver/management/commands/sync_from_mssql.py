"""Sync sample data from MS SQL Server (RestaurantChainDB) into a dedicated Django Tenant without touching 0987654321."""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import CustomerMembership, User
from apps.branches.models import Branch, Employee, QRCode, Restaurant, Table, WorkShift
from apps.catalog.models import Category, Product, ProductOption, ProductVariant
from apps.promotions.models import Promotion, PromotionRank
from apps.sqlserver.db import query_all
from apps.tenants.models import Tenant


PROTECTED_PHONES = {'0987654321'}


class Command(BaseCommand):
    help = 'Import/sync sample data from RestaurantChainDB (MS SQL Server) into Tenant "membau" without modifying 0987654321.'

    def handle(self, *args, **options):
        with transaction.atomic():
            # 1. Owner user for Tenant "membau" (never touch 0987654321)
            owner_phone = '0901000099'
            owner, created = User.objects.get_or_create(
                phone_number=owner_phone,
                defaults={
                    'role': User.Role.TENANT_OWNER,
                    'first_name': 'Chủ chuỗi',
                    'last_name': 'Membau',
                },
            )
            if created:
                owner.set_password('membau123')
                owner.save(update_fields=['password'])

            tenant, _ = Tenant.objects.get_or_create(
                subdomain='membau',
                defaults={
                    'name': 'Membau Restaurant Chain',
                    'owner': owner,
                    'is_active': True,
                    'is_deleted': False,
                },
            )
            if tenant.is_deleted or not tenant.is_active:
                tenant.is_deleted = False
                tenant.is_active = True
                tenant.save(update_fields=['is_deleted', 'is_active'])
            restaurant, _ = Restaurant.objects.get_or_create(
                tenant=tenant,
                defaults={'name': 'Membau Restaurant Chain'},
            )

            # 2. Branches
            mssql_branches = query_all("SELECT branch_id, name, building_number, street, city, manager_id FROM dbo.BRANCH ORDER BY branch_id")
            branch_map: dict[int, Branch] = {}
            for b in mssql_branches:
                addr_parts = [b.get('building_number') or '', b.get('street') or '', b.get('city') or '']
                address = ', '.join([p for p in addr_parts if p]).strip() or 'TP. Hồ Chí Minh'
                branch_obj, _ = Branch.objects.get_or_create(
                    tenant=tenant,
                    name=b['name'],
                    defaults={
                        'restaurant': restaurant,
                        'address': address,
                    },
                )
                branch_map[b['branch_id']] = branch_obj

            # 3. Tables & QRCodes
            status_map = {
                'Available': Table.Status.AVAILABLE,
                'Occupied': Table.Status.OCCUPIED,
                'Reserved': Table.Status.RESERVED,
                'Maintenance': Table.Status.MAINTENANCE,
            }
            mssql_tables = query_all("SELECT table_id, name, status, qrcode, branch_id FROM dbo.DINING_TABLE ORDER BY table_id")
            table_map: dict[int, Table] = {}
            for t in mssql_tables:
                br = branch_map.get(t['branch_id'])
                if not br:
                    continue
                mapped_status = status_map.get(t['status'], Table.Status.AVAILABLE)
                tbl, _ = Table.objects.get_or_create(
                    tenant=tenant,
                    branch=br,
                    name=t['name'],
                    defaults={
                        'status': mapped_status,
                        'is_active': mapped_status in (Table.Status.AVAILABLE, Table.Status.OCCUPIED),
                    },
                )
                table_map[t['table_id']] = tbl
                if t.get('qrcode') and not QRCode.objects.filter(code=t['qrcode']).exists() and not hasattr(tbl, 'qr_code'):
                    QRCode.objects.get_or_create(
                        tenant=tenant,
                        table=tbl,
                        defaults={'code': t['qrcode'], 'is_active': True},
                    )

            # 4. Categories
            mssql_cats = query_all("SELECT category_id, name, is_available FROM dbo.CATEGORY ORDER BY category_id")
            cat_map: dict[int, Category] = {}
            for idx, c in enumerate(mssql_cats):
                cat, _ = Category.objects.get_or_create(
                    tenant=tenant,
                    name=c['name'],
                    defaults={
                        'is_available': bool(c['is_available']),
                        'sort_order': idx,
                    },
                )
                cat_map[c['category_id']] = cat

            # 5. Products & Options/Variants
            mssql_prods = query_all(
                """
                SELECT p.product_id, p.name, p.base_price, p.is_active,
                       (SELECT TOP 1 cp.category_id FROM dbo.CATEGORY_PRODUCT cp WHERE cp.product_id = p.product_id ORDER BY cp.category_id) AS category_id,
                       ISNULL((SELECT SUM(bp.stock_available) FROM dbo.BRANCH_PRODUCT bp WHERE bp.product_id = p.product_id), 0) AS total_stock
                FROM dbo.PRODUCT p
                ORDER BY p.product_id
                """
            )
            prod_map: dict[int, Product] = {}
            for idx, p in enumerate(mssql_prods):
                cat = cat_map.get(p['category_id']) if p.get('category_id') else None
                is_avail = bool(p['is_active']) and int(p['total_stock'] or 0) > 0
                prod, _ = Product.objects.get_or_create(
                    tenant=tenant,
                    name=p['name'],
                    defaults={
                        'category': cat,
                        'base_price': Decimal(str(p['base_price'])),
                        'sort_order': idx,
                        'is_available': is_avail,
                        'is_active': bool(p['is_active']),
                    },
                )
                prod_map[p['product_id']] = prod

            mssql_opts = query_all(
                """
                SELECT pao.product_id, po.name AS option_name, pv.name AS variant_name
                FROM dbo.PRODUCT_APPLIED_OPTION pao
                JOIN dbo.PRODUCT_OPTION po ON po.product_option_id = pao.product_option_id
                LEFT JOIN dbo.PRODUCT_VARIANT pv ON pv.product_option_id = po.product_option_id
                ORDER BY pao.product_id, po.product_option_id, pv.product_variant_id
                """
            )
            for row in mssql_opts:
                prod = prod_map.get(row['product_id'])
                if not prod:
                    continue
                opt, _ = ProductOption.objects.get_or_create(
                    tenant=tenant,
                    product=prod,
                    name=row['option_name'],
                )
                if row.get('variant_name'):
                    ProductVariant.objects.get_or_create(
                        tenant=tenant,
                        option=opt,
                        name=row['variant_name'],
                        defaults={'price_adjustment': Decimal('0.00')},
                    )

            # 6. Employees (never touch PROTECTED_PHONES or users belonging to another tenant)
            role_map = {
                'Manager': User.Role.BRANCH_MANAGER,
                'Staff': User.Role.STAFF,
                'Chef': User.Role.KITCHEN_STAFF,
                'Cashier': User.Role.CASHIER,
            }
            mssql_emps = query_all(
                """
                SELECT e.user_id, u.phone, u.first_name, u.last_name, u.email, e.role, e.status, e.branch_id,
                       ISNULL((SELECT STRING_AGG(el.language, N', ') FROM dbo.EMPLOYEE_LANGUAGE el WHERE el.user_id = e.user_id), N'Tiếng Việt') AS languages
                FROM dbo.EMPLOYEE e
                JOIN dbo.USERS u ON u.user_id = e.user_id
                ORDER BY e.user_id
                """
            )
            emp_map: dict[int, Employee] = {}
            for e in mssql_emps:
                phone = (e['phone'] or '').strip()
                if not phone or phone in PROTECTED_PHONES:
                    continue
                existing_user = User.objects.filter(phone_number=phone).first()
                if existing_user:
                    # Do not steal or overwrite a user from another tenant
                    if hasattr(existing_user, 'employee_profile') and existing_user.employee_profile.tenant_id != tenant.id:
                        continue
                    user_obj = existing_user
                else:
                    user_obj = User.objects.create_user(
                        phone_number=phone,
                        password='membau123',
                        role=role_map.get(e['role'], User.Role.STAFF),
                        first_name=e['first_name'] or '',
                        last_name=e['last_name'] or '',
                        email=e['email'] or '',
                    )
                br = branch_map.get(e['branch_id'])
                emp_obj, _ = Employee.objects.get_or_create(
                    tenant=tenant,
                    user=user_obj,
                    defaults={
                        'branch': br,
                        'languages': e.get('languages') or 'Tiếng Việt',
                        'is_active': e['status'] == 'Active',
                    },
                )
                emp_map[e['user_id']] = emp_obj

            # Assign branch managers where applicable
            for b in mssql_branches:
                if b.get('manager_id') and b['manager_id'] in emp_map:
                    br = branch_map[b['branch_id']]
                    if not br.manager_id:
                        br.manager = emp_map[b['manager_id']].user
                        br.save(update_fields=['manager'])

            # 7. Shifts
            mssql_shifts = query_all("SELECT shift_id, work_date, start_time, end_time, branch_id FROM dbo.SHIFT")
            for s in mssql_shifts:
                br = branch_map.get(s['branch_id'])
                if br:
                    WorkShift.objects.get_or_create(
                        tenant=tenant,
                        branch=br,
                        work_date=s['work_date'],
                        start_time=s['start_time'],
                        defaults={'end_time': s['end_time']},
                    )

            # 8. Promotions
            mssql_promos = query_all("SELECT promotion_id, name, condition, start_date, end_date FROM dbo.PROMOTION")
            for pr in mssql_promos:
                promo_code = f"KM{pr['promotion_id']:02d}"
                promo_obj, _ = Promotion.objects.get_or_create(
                    tenant=tenant,
                    code=promo_code,
                    defaults={
                        'name': pr['name'],
                        'condition': pr.get('condition') or '',
                        'start_date': pr['start_date'],
                        'end_date': pr['end_date'],
                        'is_active': True,
                    },
                )
                p_branches = query_all("SELECT branch_id FROM dbo.PROMOTION_BRANCH WHERE promotion_id = ?", [pr['promotion_id']])
                for pb in p_branches:
                    if pb['branch_id'] in branch_map:
                        promo_obj.branches.add(branch_map[pb['branch_id']])

                p_ranks = query_all(
                    """
                    SELECT r.min_points, prk.discount_percent, prk.max_discount, prk.bonus_points
                    FROM dbo.PROMOTION_RANK prk
                    JOIN dbo.[RANK] r ON r.rank_id = prk.rank_id
                    WHERE prk.promotion_id = ?
                    """,
                    [pr['promotion_id']],
                )
                for rk in p_ranks:
                    tier = CustomerMembership.compute_tier(int(rk['min_points'] or 0))
                    PromotionRank.objects.get_or_create(
                        tenant=tenant,
                        promotion=promo_obj,
                        tier=tier,
                        defaults={
                            'discount_percent': Decimal(str(rk['discount_percent'])),
                            'max_discount': Decimal(str(rk['max_discount'])),
                            'bonus_points': int(rk['bonus_points'] or 0),
                        },
                    )

            # 9. Customers -> CustomerMembership across all active/non-deleted Tenants (never touching 0987654321)
            mssql_customers = query_all(
                """
                SELECT c.user_id, u.phone, u.first_name, u.last_name, u.email, c.loyalty_points
                FROM dbo.CUSTOMER c
                JOIN dbo.USERS u ON u.user_id = c.user_id
                ORDER BY c.user_id
                """
            )
            all_tenants = list(Tenant.objects.filter(is_deleted=False))
            synced_customers = 0
            for c in mssql_customers:
                phone = (c['phone'] or '').strip()
                if not phone or phone in PROTECTED_PHONES:
                    continue
                cust_user = User.objects.filter(phone_number=phone).first()
                if not cust_user:
                    cust_user = User.objects.create_user(
                        phone_number=phone,
                        password=None,
                        role=User.Role.CUSTOMER,
                        first_name=c['first_name'] or '',
                        last_name=c['last_name'] or '',
                        email=c['email'] or '',
                    )
                pts = max(0, int(c['loyalty_points'] or 0))
                for t in all_tenants:
                    membership, m_created = CustomerMembership.objects.get_or_create(
                        tenant=t,
                        user=cust_user,
                        defaults={'points': pts},
                    )
                    if not m_created and membership.points != pts:
                        membership.points = pts
                        membership.save(update_fields=['points', 'tier', 'updated_at'])
                synced_customers += 1

        self.stdout.write(self.style.SUCCESS(
            f'Synced RestaurantChainDB -> Tenant "{tenant.name}" (subdomain={tenant.subdomain}, owner={owner_phone}): '
            f'{len(branch_map)} branches, {len(table_map)} tables, {len(prod_map)} products, '
            f'{len(emp_map)} employees, {synced_customers} customers across {len(all_tenants)} tenants. '
            f'0987654321 untouched.'
        ))
