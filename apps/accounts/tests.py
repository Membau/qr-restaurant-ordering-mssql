from decimal import Decimal
import json
from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import CustomerMembership, MembershipTier
from apps.accounts.services import LoyaltyService
from apps.branches.models import Branch, Restaurant, Table
from apps.catalog.models import Category, Product
from apps.orders.models import Order, TableCall
from apps.tenants.models import Tenant

User = get_user_model()


class CustomerLoyaltyTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            phone_number='0911111111',
            password='password123',
            role=User.Role.TENANT_OWNER,
        )
        self.tenant_a = Tenant.objects.create(
            name='Quán A',
            subdomain='quana',
            owner=self.owner,
            is_active=True,
        )
        self.tenant_b = Tenant.objects.create(
            name='Quán B',
            subdomain='quanb',
            owner=self.owner,
            is_active=True,
        )
        self.restaurant_a = Restaurant.objects.create(tenant=self.tenant_a, name='Quán A')
        self.branch_a = Branch.objects.create(
            tenant=self.tenant_a,
            restaurant=self.restaurant_a,
            name='Chi nhánh 1',
            address='123 ABC',
        )
        self.table_a = Table.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            name='Bàn 1',
            is_active=True,
        )
        self.category_a = Category.objects.create(tenant=self.tenant_a, name='Món chính')
        self.product_a = Product.objects.create(
            tenant=self.tenant_a,
            category=self.category_a,
            name='Lẩu Thái',
            base_price=Decimal('200000.00'),
        )
        self.customer = User.objects.create_user(
            phone_number='0988888888',
            password='password123',
            role=User.Role.CUSTOMER,
        )

    def test_tier_thresholds_and_discount_rates(self):
        cases = [
            (0, MembershipTier.NONE, Decimal('0.00')),
            (99, MembershipTier.NONE, Decimal('0.00')),
            (100, MembershipTier.SILVER, Decimal('0.02')),
            (499, MembershipTier.SILVER, Decimal('0.02')),
            (500, MembershipTier.GOLD, Decimal('0.05')),
            (1499, MembershipTier.GOLD, Decimal('0.05')),
            (1500, MembershipTier.DIAMOND, Decimal('0.07')),
            (2999, MembershipTier.DIAMOND, Decimal('0.07')),
            (3000, MembershipTier.BLACK, Decimal('0.10')),
            (10000, MembershipTier.BLACK, Decimal('0.10')),
        ]
        for pts, expected_tier, expected_rate in cases:
            membership = CustomerMembership(tenant=self.tenant_a, user=self.customer, points=pts)
            membership.recompute_tier()
            self.assertEqual(membership.tier, expected_tier)
            self.assertEqual(membership.discount_rate, expected_rate)

    def test_per_tenant_isolation(self):
        CustomerMembership.objects.create(tenant=self.tenant_a, user=self.customer, points=1600)
        CustomerMembership.objects.create(tenant=self.tenant_b, user=self.customer, points=50)

        info_a = LoyaltyService.get_membership_for_display(self.tenant_a, self.customer)
        info_b = LoyaltyService.get_membership_for_display(self.tenant_b, self.customer)

        self.assertEqual(info_a['tier'], MembershipTier.DIAMOND)
        self.assertEqual(info_a['discount_percent'], 7)
        self.assertEqual(info_b['tier'], MembershipTier.NONE)
        self.assertEqual(info_b['discount_percent'], 0)

    def test_award_points_on_paid_order_is_idempotent(self):
        order = Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.PENDING,
            total_amount=Decimal('550000.00'),
            final_amount=Decimal('550000.00'),
        )
        # Marking COMPLETED (dishes served) must NOT award points before payment
        order.status = Order.Status.COMPLETED
        order.save()
        self.assertFalse(CustomerMembership.objects.filter(tenant=self.tenant_a, user=self.customer).exists())

        # Marking is_paid=True awards points idempotently
        order.is_paid = True
        order.save()

        membership = CustomerMembership.objects.get(tenant=self.tenant_a, user=self.customer)
        self.assertEqual(membership.points, 550)
        self.assertEqual(membership.tier, MembershipTier.GOLD)

        order.refresh_from_db()
        self.assertTrue(order.points_awarded)

        # Save again — should not award duplicate points
        order.save()
        membership.refresh_from_db()
        self.assertEqual(membership.points, 550)

    def test_qr_cart_submit_applies_tier_discount_for_logged_in_customer(self):
        CustomerMembership.objects.create(tenant=self.tenant_a, user=self.customer, points=3000)

        client = Client(HTTP_HOST='127.0.0.1:8000')
        client.force_login(self.customer)

        add_resp = client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': str(self.product_a.id), 'quantity': 2}),
            content_type='application/json',
        )
        self.assertEqual(add_resp.status_code, 200)

        submit_resp = client.post(
            reverse('cart_submit'),
            data={'table_id': str(self.table_a.id)},
        )
        self.assertEqual(submit_resp.status_code, 200)
        payload = submit_resp.json()
        self.assertTrue(payload['success'])
        self.assertEqual(Decimal(payload['total_amount']), Decimal('400000.00'))
        self.assertEqual(Decimal(payload['discount_amount']), Decimal('40000.00'))  # 10% BLACK tier
        self.assertEqual(Decimal(payload['final_amount']), Decimal('360000.00'))

        order = Order.objects.get(id=payload['order_id'])
        self.assertEqual(order.user, self.customer)

    def test_qr_guest_and_quick_register_flows(self):
        client = Client(HTTP_HOST='127.0.0.1:8000')

        # First scan: unauthenticated & not guest -> show_loyalty_prompt is True
        resp1 = client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        self.assertEqual(resp1.status_code, 200)
        self.assertTrue(resp1.context['show_loyalty_prompt'])

        # Choose Guest
        guest_resp = client.post(reverse('qr_customer_guest'))
        self.assertEqual(guest_resp.status_code, 200)
        resp2 = client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        self.assertFalse(resp2.context['show_loyalty_prompt'])

        # Quick register from QR
        reg_resp = client.post(
            reverse('qr_customer_register'),
            data={
                'phone_number': '0977777777',
                'password': 'secret123',
                'table_id': str(self.table_a.id),
            },
        )
        self.assertEqual(reg_resp.status_code, 200)
        self.assertTrue(reg_resp.json()['success'])

        new_user = User.objects.get(phone_number='0977777777')
        self.assertEqual(new_user.role, User.Role.CUSTOMER)
        self.assertTrue(CustomerMembership.objects.filter(tenant=self.tenant_a, user=new_user).exists())

    def test_update_order_status_completed_does_not_auto_mark_paid_until_confirm_payment(self):
        order = Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.SERVING,
            total_amount=Decimal('250000.00'),
            final_amount=Decimal('250000.00'),
        )
        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        session = admin_client.session
        session['tenant_id'] = str(self.tenant_a.id)
        session.save()

        # Staff marks dish status COMPLETED in orders screen
        url = reverse('update_order_status', args=[order.id])
        resp1 = admin_client.post(url, {'status': 'COMPLETED'})
        self.assertEqual(resp1.status_code, 200)

        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertFalse(order.is_paid)
        self.assertFalse(order.points_awarded)
        self.assertFalse(CustomerMembership.objects.filter(tenant=self.tenant_a, user=self.customer).exists())

        # Table detail STILL shows confirm-payment button (NOT "Đã thanh toán")
        td_html = admin_client.get(reverse('table_detail', args=[self.table_a.id])).content.decode('utf-8')
        self.assertIn('Xác nhận đã thanh toán', td_html)

        # Now staff confirms payment -> marks is_paid=True and awards points idempotently
        pay_resp = admin_client.post(reverse('confirm_table_payment', args=[self.table_a.id]))
        self.assertEqual(pay_resp.status_code, 302)

        order.refresh_from_db()
        self.assertTrue(order.is_paid)
        self.assertTrue(order.points_awarded)
        membership = CustomerMembership.objects.get(tenant=self.tenant_a, user=self.customer)
        self.assertEqual(membership.points, 250)
        self.assertEqual(membership.tier, MembershipTier.SILVER)

        # Calling award_points_for_order again does not double-award
        LoyaltyService.award_points_for_order(order.id)
        membership.refresh_from_db()
        self.assertEqual(membership.points, 250)

    def test_qr_checkout_creates_table_call_keeps_table_open_and_defers_points(self):
        Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.SERVING,
            total_amount=Decimal('300000.00'),
            final_amount=Decimal('300000.00'),
        )
        client = Client(HTTP_HOST='127.0.0.1:8000')
        client.force_login(self.customer)

        resp = client.post(
            reverse('qr_checkout'),
            data=json.dumps({'table_id': str(self.table_a.id), 'payment_method': 'TRANSFER'}),
            content_type='application/json',
        )
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        self.assertTrue(payload['success'])
        self.assertEqual(payload['payment_method'], 'TRANSFER')

        self.table_a.refresh_from_db()
        self.assertTrue(self.table_a.is_active)

        call = TableCall.objects.get(table=self.table_a, is_resolved=False)
        self.assertIn('Chuyển khoản QR', call.note)
        self.assertFalse(CustomerMembership.objects.filter(tenant=self.tenant_a, user=self.customer).exists())

    def test_confirm_table_payment_completes_orders_awards_points_resolves_calls_and_keeps_table_open(self):
        from apps.branches.models import Employee

        order = Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.SERVING,
            total_amount=Decimal('200000.00'),
            final_amount=Decimal('200000.00'),
        )
        call = TableCall.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            note='Yêu cầu thanh toán (Tiền mặt)',
            is_resolved=False,
        )
        staff_user = User.objects.create_user(
            phone_number='0966666661', password='pw', role=User.Role.STAFF
        )
        Employee.objects.create(tenant=self.tenant_a, user=staff_user, branch=self.branch_a)
        client = Client(HTTP_HOST='127.0.0.1:8000')
        client.force_login(staff_user)
        session = client.session
        session['tenant_id'] = str(self.tenant_a.id)
        session.save()

        resp = client.post(reverse('confirm_table_payment', args=[self.table_a.id]))
        self.assertEqual(resp.status_code, 302)
        self.assertIn(f'/tenant-admin/table/{self.table_a.id}/', resp.url)

        order.refresh_from_db()
        call.refresh_from_db()
        self.table_a.refresh_from_db()
        self.assertEqual(order.status, Order.Status.COMPLETED)
        self.assertTrue(order.points_awarded)
        self.assertTrue(call.is_resolved)
        self.assertTrue(self.table_a.is_active)  # Table stays open for staff to close later

        membership = CustomerMembership.objects.get(tenant=self.tenant_a, user=self.customer)
        self.assertEqual(membership.points, 200)
        self.assertEqual(membership.tier, MembershipTier.SILVER)

    def test_staff_management_rbac_blocks_staff_and_limits_branch_manager(self):
        from apps.branches.models import Employee

        for role, phone in [
            (User.Role.STAFF, '0955555551'),
            (User.Role.CASHIER, '0955555552'),
            (User.Role.KITCHEN_STAFF, '0955555553'),
        ]:
            u = User.objects.create_user(phone_number=phone, password='pw', role=role)
            Employee.objects.create(tenant=self.tenant_a, user=u, branch=self.branch_a)
            c = Client(HTTP_HOST='127.0.0.1:8000')
            c.force_login(u)
            s = c.session
            s['tenant_id'] = str(self.tenant_a.id)
            s.save()
            self.assertEqual(c.get(reverse('staff_management')).status_code, 403)
            self.assertEqual(
                c.post(reverse('staff_management'), {'phone_number': '0944444444', 'password': 'pw', 'role': 'STAFF'}).status_code,
                403,
            )

        # BRANCH_MANAGER can access and create STAFF, but attempting BRANCH_MANAGER downgrades to STAFF
        manager = User.objects.create_user(
            phone_number='0955555554', password='pw', role=User.Role.BRANCH_MANAGER
        )
        Employee.objects.create(tenant=self.tenant_a, user=manager, branch=self.branch_a)
        mc = Client(HTTP_HOST='127.0.0.1:8000')
        mc.force_login(manager)
        ms = mc.session
        ms['tenant_id'] = str(self.tenant_a.id)
        ms.save()
        self.assertEqual(mc.get(reverse('staff_management')).status_code, 200)
        resp = mc.post(
            reverse('staff_management'),
            {'phone_number': '0944444445', 'password': 'pw', 'role': 'BRANCH_MANAGER'},
        )
        self.assertEqual(resp.status_code, 302)
        created = User.objects.get(phone_number='0944444445')
        self.assertEqual(created.role, User.Role.STAFF)
        self.assertTrue(Employee.objects.filter(tenant=self.tenant_a, user=created).exists())

    def test_shift_handover_start_prevent_duplicate_and_end_with_note(self):
        from apps.branches.models import Employee, ShiftRecord

        staff_user = User.objects.create_user(
            phone_number='0933333331', password='pw', role=User.Role.STAFF
        )
        Employee.objects.create(tenant=self.tenant_a, user=staff_user, branch=self.branch_a)
        client = Client(HTTP_HOST='127.0.0.1:8000')
        client.force_login(staff_user)
        session = client.session
        session['tenant_id'] = str(self.tenant_a.id)
        session.save()

        url = reverse('shift_handover')
        self.assertEqual(client.get(url).status_code, 200)

        # Start shift
        resp1 = client.post(url, {'action': 'start_shift'})
        self.assertEqual(resp1.status_code, 302)
        self.assertEqual(ShiftRecord.objects.filter(tenant=self.tenant_a, user=staff_user, status='OPEN').count(), 1)

        # Duplicate start_shift does not create a second OPEN shift
        client.post(url, {'action': 'start_shift'})
        self.assertEqual(ShiftRecord.objects.filter(tenant=self.tenant_a, user=staff_user, status='OPEN').count(), 1)

        # End shift with handover note
        resp2 = client.post(url, {'action': 'end_shift', 'handover_note': 'Bàn T1 còn 1 món chưa lên'})
        self.assertEqual(resp2.status_code, 302)
        shift = ShiftRecord.objects.get(tenant=self.tenant_a, user=staff_user)
        self.assertEqual(shift.status, ShiftRecord.Status.CLOSED)
        self.assertIsNotNone(shift.ended_at)
        self.assertEqual(shift.handover_note, 'Bàn T1 còn 1 món chưa lên')

    def test_qr_landing_clean_light_emerald_ui_and_context(self):
        rec_product = Product.objects.create(
            tenant=self.tenant_a,
            category=self.category_a,
            name='Trà Đào "Đặc Biệt"',
            description='Đào ngâm giòn thơm',
            base_price=Decimal('45000.00'),
            is_recommended=True,
        )
        client = Client(HTTP_HOST='127.0.0.1:8000')
        session = client.session
        session['cart'] = {str(rec_product.id): 2}
        session['qr_guest_mode'] = True
        session.save()

        resp = client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        self.assertEqual(resp.status_code, 200)
        html = resp.content.decode('utf-8')

        self.assertIn('id="menu-search-input"', html)
        self.assertIn('id="best-seller-section"', html)
        self.assertIn('id="dish-detail-sheet"', html)
        self.assertIn('id="initial-cart-data"', html)
        self.assertIn(f'"{rec_product.id}": 2', html)
        self.assertNotIn('polyfill.io', html.lower())

        # Closed table renders clean closed state
        self.table_a.is_active = False
        self.table_a.save(update_fields=['is_active'])
        closed_resp = client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        self.assertEqual(closed_resp.status_code, 200)
        self.assertIn('Bàn Chưa Mở', closed_resp.content.decode('utf-8'))

    def test_payment_confirmation_clears_customer_orders_and_updates_table_status_endpoint(self):
        from apps.branches.models import Employee

        order = Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.SERVING,
            total_amount=Decimal('200000.00'),
            final_amount=Decimal('200000.00'),
        )
        cust_client = Client(HTTP_HOST='127.0.0.1:8000')
        cust_client.force_login(self.customer)

        # Before payment: order appears in status endpoint and landing page
        status_before = cust_client.get(f"{reverse('qr_table_status')}?table_id={self.table_a.id}")
        self.assertEqual(status_before.status_code, 200)
        data_before = status_before.json()
        self.assertTrue(data_before['is_active'])
        self.assertIsNone(data_before['last_paid_at'])
        self.assertEqual(data_before['active_orders_count'], 1)
        self.assertEqual(Decimal(data_before['total_bill']), Decimal('200000.00'))

        landing_before = cust_client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        self.assertIn('1 lượt gọi món', landing_before.content.decode('utf-8'))

        # Staff confirms payment
        staff_user = User.objects.create_user(
            phone_number='0966666699', password='pw', role=User.Role.STAFF
        )
        Employee.objects.create(tenant=self.tenant_a, user=staff_user, branch=self.branch_a)
        staff_client = Client(HTTP_HOST='127.0.0.1:8000')
        staff_client.force_login(staff_user)
        s = staff_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()

        pay_resp = staff_client.post(reverse('confirm_table_payment', args=[self.table_a.id]))
        self.assertEqual(pay_resp.status_code, 302)

        self.table_a.refresh_from_db()
        self.assertTrue(self.table_a.is_active)
        self.assertIsNotNone(self.table_a.last_paid_at)

        # After payment: customer status shows empty active orders & updated points
        status_after = cust_client.get(f"{reverse('qr_table_status')}?table_id={self.table_a.id}")
        self.assertEqual(status_after.status_code, 200)
        data_after = status_after.json()
        self.assertTrue(data_after['is_active'])
        self.assertIsNotNone(data_after['last_paid_at'])
        self.assertEqual(data_after['active_orders_count'], 0)
        self.assertEqual(Decimal(data_after['total_bill']), Decimal('0'))
        self.assertEqual(data_after['membership']['points'], 200)

        landing_after = cust_client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}")
        html_after = landing_after.content.decode('utf-8')
        self.assertIn('0 lượt gọi món', html_after)
        self.assertIn('id="payment-success-modal"', html_after)

        # Paid orders cannot be re-checked out
        checkout_again = cust_client.post(
            reverse('qr_checkout'),
            data=json.dumps({'table_id': str(self.table_a.id), 'payment_method': 'CASH'}),
            content_type='application/json',
        )
        self.assertEqual(checkout_again.status_code, 400)

        # Placing a new order on the still-open table shows up as a fresh round
        Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.PENDING,
            total_amount=Decimal('50000.00'),
            final_amount=Decimal('50000.00'),
        )
        status_new_round = cust_client.get(f"{reverse('qr_table_status')}?table_id={self.table_a.id}").json()
        self.assertEqual(status_new_round['active_orders_count'], 1)
        self.assertEqual(Decimal(status_new_round['total_bill']), Decimal('50000.00'))

    def test_menu_reorder_categories_and_products_reflects_on_admin_and_qr(self):
        cat_2 = Category.objects.create(tenant=self.tenant_a, name='Đồ uống', sort_order=1)
        prod_2 = Product.objects.create(
            tenant=self.tenant_a,
            category=self.category_a,
            name='Bò Mỹ',
            base_price=Decimal('150000.00'),
            sort_order=1,
        )
        prod_drink = Product.objects.create(
            tenant=self.tenant_a,
            category=cat_2,
            name='Trà Chanh',
            base_price=Decimal('25000.00'),
            sort_order=0,
        )

        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        s = admin_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()

        # Reorder categories: cat_2 first, then category_a
        resp_cat = admin_client.post(
            reverse('reorder_menu'),
            data=json.dumps({'type': 'category', 'ordered_ids': [str(cat_2.id), str(self.category_a.id)]}),
            content_type='application/json',
        )
        self.assertEqual(resp_cat.status_code, 200)
        self.assertTrue(resp_cat.json()['success'])

        # Reorder products in category_a: prod_2 first, then product_a
        resp_prod = admin_client.post(
            reverse('reorder_menu'),
            data=json.dumps({'type': 'product', 'ordered_ids': [str(prod_2.id), str(self.product_a.id)]}),
            content_type='application/json',
        )
        self.assertEqual(resp_prod.status_code, 200)
        self.assertTrue(resp_prod.json()['success'])

        # Verify admin menu ordering
        menu_html = admin_client.get(reverse('menu_management')).content.decode('utf-8')
        self.assertLess(menu_html.index('Đồ uống'), menu_html.index('Món chính'))
        self.assertLess(menu_html.index('Bò Mỹ'), menu_html.index('Lẩu Thái'))

        # Verify customer QR ordering
        cust_client = Client(HTTP_HOST='127.0.0.1:8000')
        qr_html = cust_client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}").content.decode('utf-8')
        self.assertLess(qr_html.index(f'cat-{cat_2.id}'), qr_html.index(f'cat-{self.category_a.id}'))
        self.assertLess(qr_html.index('Bò Mỹ'), qr_html.index('Lẩu Thái'))
        self.assertIn(prod_drink.name, qr_html)

    def test_staff_edit_table_bill_update_add_remove_recalculates_totals(self):
        from apps.orders.models import OrderItem

        # Customer is GOLD tier (5% discount)
        CustomerMembership.objects.create(tenant=self.tenant_a, user=self.customer, points=500)
        prod_2 = Product.objects.create(
            tenant=self.tenant_a,
            category=self.category_a,
            name='Trà Đào',
            base_price=Decimal('50000.00'),
        )
        order = Order.objects.create(
            tenant=self.tenant_a,
            branch=self.branch_a,
            table=self.table_a,
            user=self.customer,
            status=Order.Status.CONFIRMED,
            total_amount=Decimal('200000.00'),
            discount_amount=Decimal('10000.00'),
            final_amount=Decimal('190000.00'),
        )
        item = OrderItem.objects.create(
            tenant=self.tenant_a,
            order=order,
            product=self.product_a,
            quantity=1,
            price=Decimal('200000.00'),
        )

        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        s = admin_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()
        edit_url = reverse('edit_table_bill', args=[self.table_a.id])

        # 1. Increase quantity of product_a to 2 -> subtotal 400,000, 5% discount = 20,000, final = 380,000
        resp1 = admin_client.post(edit_url, {'action': 'update_item', 'item_id': str(item.id), 'quantity': '2'})
        self.assertEqual(resp1.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal('400000.00'))
        self.assertEqual(order.discount_amount, Decimal('20000.00'))
        self.assertEqual(order.final_amount, Decimal('380000.00'))

        # 2. Add prod_2 (qty 2 = 100,000) -> subtotal 500,000, 5% discount = 25,000, final = 475,000
        resp2 = admin_client.post(edit_url, {'action': 'add_item', 'product_id': str(prod_2.id), 'quantity': '2'})
        self.assertEqual(resp2.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal('500000.00'))
        self.assertEqual(order.final_amount, Decimal('475000.00'))

        # 3. Remove product_a -> only prod_2 remains (100,000 -> final 95,000)
        resp3 = admin_client.post(edit_url, {'action': 'remove_item', 'item_id': str(item.id)})
        self.assertEqual(resp3.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.total_amount, Decimal('100000.00'))
        self.assertEqual(order.final_amount, Decimal('95000.00'))

        # 4. Remove last remaining item -> order becomes CANCELLED with 0 total
        remaining_item = order.items.first()
        resp4 = admin_client.post(edit_url, {'action': 'remove_item', 'item_id': str(remaining_item.id)})
        self.assertEqual(resp4.status_code, 302)
        order.refresh_from_db()
        self.assertEqual(order.status, Order.Status.CANCELLED)
        self.assertEqual(order.final_amount, Decimal('0.00'))

    def test_product_option_and_variant_admin_crud_and_qr_cart_pricing(self):
        from apps.catalog.models import ProductOption, ProductVariant
        from apps.orders.models import OrderItem

        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        s = admin_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()

        # 1. Admin creates Option "Kích cỡ" and Variant "Size L (+15,000)"
        resp_opt = admin_client.post(
            reverse('menu_management'),
            {
                'action': 'add_option',
                'product_id': str(self.product_a.id),
                'option_name': 'Kích cỡ',
                'is_required': 'on',
            },
        )
        self.assertEqual(resp_opt.status_code, 302)
        self.assertIn(f'open_variants={self.product_a.id}', resp_opt.url)

        opt = ProductOption.objects.get(tenant=self.tenant_a, product=self.product_a, name='Kích cỡ')
        self.assertTrue(opt.is_required)

        resp_var = admin_client.post(
            reverse('menu_management'),
            {
                'action': 'add_variant',
                'option_id': str(opt.id),
                'variant_name': 'Size L',
                'price_adjustment': '15000',
            },
        )
        self.assertEqual(resp_var.status_code, 302)
        var = ProductVariant.objects.get(tenant=self.tenant_a, option=opt, name='Size L')
        self.assertEqual(var.price_adjustment, Decimal('15000.00'))

        # 2. Customer sees variant options on QR landing page
        cust_client = Client(HTTP_HOST='127.0.0.1:8000')
        qr_html = cust_client.get(f"{reverse('qr_landing')}?table_id={self.table_a.id}").content.decode('utf-8')
        self.assertIn('products-options-data', qr_html)
        self.assertIn('Size L', qr_html)

        # 3. Customer adds product with Size L variant (qty=2) and submits order
        add_resp = cust_client.post(
            reverse('cart_add'),
            data=json.dumps({
                'product_id': str(self.product_a.id),
                'variant_ids': [str(var.id)],
                'quantity': 2,
            }),
            content_type='application/json',
        )
        self.assertEqual(add_resp.status_code, 200)
        self.assertTrue(add_resp.json()['success'])

        sub_resp = cust_client.post(reverse('cart_submit'), {'table_id': str(self.table_a.id)})
        self.assertEqual(sub_resp.status_code, 200)
        payload = sub_resp.json()
        # (200,000 + 15,000) * 2 = 430,000
        self.assertEqual(Decimal(payload['total_amount']), Decimal('430000.00'))

        order_item = OrderItem.objects.get(order_id=payload['order_id'])
        self.assertEqual(order_item.variant, var)
        self.assertEqual(order_item.price, Decimal('215000.00'))
        self.assertEqual(order_item.notes, 'Kích cỡ: Size L')

        # 4. Admin deletes variant and option
        admin_client.post(reverse('menu_management'), {'action': 'delete_variant', 'variant_id': str(var.id)})
        self.assertFalse(ProductVariant.objects.filter(id=var.id).exists())
        admin_client.post(reverse('menu_management'), {'action': 'delete_option', 'option_id': str(opt.id)})
        self.assertFalse(ProductOption.objects.filter(id=opt.id).exists())

    def test_promotion_crud_validation_apply_and_bonus_points(self):
        from datetime import timedelta
        from django.utils import timezone
        from apps.promotions.models import Promotion, PromotionRank

        today = timezone.localdate()
        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        s = admin_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()

        # 1. Admin creates GOLD-only promotion VIP20 (20%, max 50,000, +30 bonus points) for branch_a
        resp = admin_client.post(
            reverse('promotion_management'),
            {
                'action': 'add_promotion',
                'code': 'vip20',
                'name': 'Ưu đãi Vàng 20%',
                'condition': 'Dành cho hạng Vàng',
                'start_date': (today - timedelta(days=1)).isoformat(),
                'end_date': (today + timedelta(days=5)).isoformat(),
                'branch_ids': [str(self.branch_a.id)],
                'tier_enabled_GOLD': 'on',
                'tier_discount_GOLD': '20',
                'tier_max_GOLD': '50000',
                'tier_bonus_GOLD': '30',
            },
        )
        self.assertEqual(resp.status_code, 302)
        promo = Promotion.objects.get(tenant=self.tenant_a, code='VIP20')
        self.assertTrue(PromotionRank.objects.filter(promotion=promo, tier=MembershipTier.GOLD).exists())

        # 2. Customer with SILVER (100 pts) cannot apply GOLD-only promo
        membership = CustomerMembership.objects.create(tenant=self.tenant_a, user=self.customer, points=100)
        cust_client = Client(HTTP_HOST='127.0.0.1:8000')
        cust_client.force_login(self.customer)
        cust_client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': str(self.product_a.id), 'quantity': 2}),
            content_type='application/json',
        )
        fail_rank = cust_client.post(
            reverse('qr_apply_promotion'),
            data=json.dumps({'table_id': str(self.table_a.id), 'code': 'VIP20'}),
            content_type='application/json',
        )
        self.assertEqual(fail_rank.status_code, 400)
        self.assertFalse(fail_rank.json()['success'])

        # 3. Upgrade customer to GOLD (500 pts) -> apply succeeds with max_discount cap 50,000 on 400,000 subtotal
        membership.points = 500
        membership.save()
        ok_resp = cust_client.post(
            reverse('qr_apply_promotion'),
            data=json.dumps({'table_id': str(self.table_a.id), 'code': 'VIP20'}),
            content_type='application/json',
        )
        self.assertEqual(ok_resp.status_code, 200)
        ok_data = ok_resp.json()
        self.assertTrue(ok_data['success'])
        self.assertEqual(Decimal(ok_data['discount_amount']), Decimal('50000.00'))
        self.assertEqual(Decimal(ok_data['final_total']), Decimal('350000.00'))
        self.assertEqual(ok_data['bonus_points'], 30)

        # 4. Submit order attaches promotion and applies 50,000 discount
        sub_resp = cust_client.post(
            reverse('cart_submit'),
            {'table_id': str(self.table_a.id), 'promotion_code': 'VIP20'},
        )
        self.assertEqual(sub_resp.status_code, 200)
        sub_data = sub_resp.json()
        self.assertEqual(sub_data['promotion_code'], 'VIP20')
        self.assertEqual(Decimal(sub_data['discount_amount']), Decimal('50000.00'))
        self.assertEqual(Decimal(sub_data['final_amount']), Decimal('350000.00'))

        # 5. Staff confirms payment -> awards 350 base points + 30 bonus points = 880 total
        admin_client.post(reverse('confirm_table_payment', args=[self.table_a.id]))
        membership.refresh_from_db()
        self.assertEqual(membership.points, 500 + 350 + 30)

        # 6. Expired promotion is rejected
        promo.end_date = today - timedelta(days=1)
        promo.save(update_fields=['end_date'])
        exp_resp = cust_client.post(
            reverse('qr_apply_promotion'),
            data=json.dumps({'table_id': str(self.table_a.id), 'code': 'VIP20'}),
            content_type='application/json',
        )
        self.assertEqual(exp_resp.status_code, 400)

    def test_product_availability_edit_branch_staff_r1_r2_workshift_r6_and_table_status(self):
        from apps.branches.models import Branch, Employee, Table, WorkShift

        admin_client = Client(HTTP_HOST='127.0.0.1:8000')
        admin_client.force_login(self.owner)
        s = admin_client.session
        s['tenant_id'] = str(self.tenant_a.id)
        s.save()

        # 1. Toggle product availability (Hết món) -> blocks cart_submit
        resp_toggle = admin_client.post(
            reverse('menu_management'),
            {'action': 'toggle_availability', 'product_id': str(self.product_a.id)},
        )
        self.assertEqual(resp_toggle.status_code, 302)
        self.product_a.refresh_from_db()
        self.assertFalse(self.product_a.is_available)

        cust_client = Client(HTTP_HOST='127.0.0.1:8000')
        cust_client.post(
            reverse('cart_add'),
            data=json.dumps({'product_id': str(self.product_a.id), 'quantity': 1}),
            content_type='application/json',
        )
        sub_blocked = cust_client.post(reverse('cart_submit'), {'table_id': str(self.table_a.id)})
        self.assertEqual(sub_blocked.status_code, 400)
        self.assertIn('hết hàng', sub_blocked.json()['error'])

        # 2. Edit product
        admin_client.post(
            reverse('menu_management'),
            {
                'action': 'edit_product',
                'product_id': str(self.product_a.id),
                'product_name': 'Lẩu Thái Tomyum',
                'base_price': '220000',
                'category_id': str(self.category_a.id),
                'is_recommended': 'on',
            },
        )
        self.product_a.refresh_from_db()
        self.assertEqual(self.product_a.name, 'Lẩu Thái Tomyum')
        self.assertEqual(self.product_a.base_price, Decimal('220000.00'))
        self.assertTrue(self.product_a.is_recommended)

        # 3. Create Branch 2 via branch_management
        resp_br = admin_client.post(
            reverse('branch_management'),
            {'action': 'add_branch', 'name': 'Chi nhánh 2', 'address': '456 XYZ', 'phone': '0281234567'},
        )
        self.assertEqual(resp_br.status_code, 302)
        branch_2 = Branch.objects.get(tenant=self.tenant_a, name='Chi nhánh 2')
        table_b2 = Table.objects.create(tenant=self.tenant_a, branch=branch_2, name='B2-T1')

        # 4. Staff R1 (supervisor must be manager in same branch) & R2 (assigned table in same branch)
        mgr_u = User.objects.create_user(phone_number='0922222201', password='pw', role=User.Role.BRANCH_MANAGER)
        mgr_emp = Employee.objects.create(tenant=self.tenant_a, user=mgr_u, branch=self.branch_a)
        # Violating R1: manager of branch_a supervising staff of branch_2
        r1_resp = admin_client.post(
            reverse('staff_management'),
            {
                'action': 'add_staff',
                'phone_number': '0922222202',
                'password': 'pw',
                'role': 'STAFF',
                'branch_id': str(branch_2.id),
                'supervisor_id': str(mgr_emp.id),
            },
        )
        self.assertEqual(r1_resp.status_code, 200)
        self.assertIn('Vi phạm R1', r1_resp.content.decode('utf-8'))

        # Valid staff in branch_a supervised by mgr_emp
        ok_staff = admin_client.post(
            reverse('staff_management'),
            {
                'action': 'add_staff',
                'phone_number': '0922222203',
                'password': 'pw',
                'role': 'STAFF',
                'first_name': 'Bình',
                'last_name': 'Trần',
                'languages': 'Tiếng Việt, Tiếng Anh',
                'branch_id': str(self.branch_a.id),
                'supervisor_id': str(mgr_emp.id),
            },
        )
        self.assertEqual(ok_staff.status_code, 302)
        emp_a = Employee.objects.get(tenant=self.tenant_a, user__phone_number='0922222203')
        self.assertEqual(emp_a.supervisor, mgr_emp)

        # Violating R2: assign table from branch_2 to emp_a (branch_a)
        r2_resp = admin_client.post(
            reverse('staff_management'),
            {'action': 'assign_tables', 'employee_id': str(emp_a.id), 'table_ids': [str(table_b2.id)]},
        )
        self.assertEqual(r2_resp.status_code, 200)
        self.assertIn('Vi phạm R2', r2_resp.content.decode('utf-8'))

        # 5. WorkShift + R6 validation
        admin_client.post(
            reverse('shift_handover'),
            {
                'action': 'create_work_shift',
                'branch_id': str(branch_2.id),
                'work_date': '2026-12-10',
                'start_time': '09:00',
                'end_time': '15:00',
            },
        )
        ws = WorkShift.objects.get(tenant=self.tenant_a, branch=branch_2)
        r6_resp = admin_client.post(
            reverse('shift_handover'),
            {'action': 'assign_shift_employee', 'shift_id': str(ws.id), 'employee_id': str(emp_a.id)},
        )
        self.assertEqual(r6_resp.status_code, 200)
        self.assertIn('Vi phạm R6', r6_resp.content.decode('utf-8'))

        # 6. Table status MAINTENANCE sets is_active=False
        admin_client.post(
            reverse('update_table_status', args=[self.table_a.id]),
            {'status': 'MAINTENANCE'},
        )
        self.table_a.refresh_from_db()
        self.assertEqual(self.table_a.status, Table.Status.MAINTENANCE)
        self.assertFalse(self.table_a.is_active)

        # 7. Cross-tenant isolation in branch_management managers dropdown & POST
        other_owner = User.objects.create_user(
            phone_number='0999000111',
            password='pw',
            role=User.Role.TENANT_OWNER,
        )
        branch_page = admin_client.get(reverse('branch_management'))
        self.assertEqual(branch_page.status_code, 200)
        self.assertNotIn('0999000111', branch_page.content.decode('utf-8'))
        admin_client.post(
            reverse('branch_management'),
            {
                'action': 'update_branch',
                'branch_id': str(branch_2.id),
                'name': branch_2.name,
                'address': branch_2.address,
                'manager_id': str(other_owner.id),
            },
        )
        branch_2.refresh_from_db()
        self.assertIsNone(branch_2.manager)
