import uuid

from django.test import Client, TestCase
from django.urls import reverse

from apps.sqlserver import services
from apps.sqlserver.db import SQLBusinessError


class SQLServerBTL2IntegrationTests(TestCase):
    def setUp(self):
        self.client = Client()

    def test_all_sql_screens_render_200(self):
        urls = [
            reverse('sql_dashboard'),
            reverse('sql_menu'),
            reverse('sql_menu_search'),
            reverse('sql_tables'),
            reverse('sql_orders'),
            reverse('sql_staff'),
            reverse('sql_shifts'),
            reverse('sql_customers'),
            reverse('sql_qr_landing') + '?qrcode=QR-CN1-B01',
        ]
        for url in urls:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'Failed on {url}')

    def test_screen_3_1_product_crud_and_sql_errors(self):
        unique_name = f'Món Test SQL {uuid.uuid4().hex[:6]}'
        # 1. Insert via sp_Product_Insert
        pid = services.insert_product(name=unique_name, base_price=50000, image='test.jpg', category_id=1)
        self.assertGreater(pid, 0)

        try:
            # 2. Duplicate name triggers THROW 50001
            with self.assertRaises(SQLBusinessError) as ctx:
                services.insert_product(name=unique_name, base_price=50000)
            self.assertIn('đã tồn tại', ctx.exception.message)

            # 3. >50% price jump triggers THROW 50001
            with self.assertRaises(SQLBusinessError) as ctx2:
                services.update_product(product_id=pid, name=unique_name, base_price=120000)
            self.assertIn('chênh quá 50', ctx2.exception.message)

            # 4. Valid update succeeds
            updated = services.update_product(product_id=pid, name=unique_name + ' Updated', base_price=60000)
            self.assertEqual(updated['name'], unique_name + ' Updated')
        finally:
            # 5. Delete via sp_Product_Delete (HARD_DELETE since no order history)
            del_res = services.delete_product(pid)
            self.assertEqual(del_res['delete_type'], 'HARD_DELETE')

    def test_screen_3_2_search_and_csv_xlsx_exports(self):
        csv_resp = self.client.get(reverse('sql_menu_search'), {'keyword': 'Lẩu', 'export': 'csv'})
        self.assertEqual(csv_resp.status_code, 200)
        self.assertIn('text/csv', csv_resp['Content-Type'])

        xlsx_resp = self.client.get(reverse('sql_menu_search'), {'keyword': 'Lẩu', 'export': 'xlsx'})
        self.assertEqual(xlsx_resp.status_code, 200)
        self.assertIn('spreadsheetml', xlsx_resp['Content-Type'])

    def test_screen_3_3_dashboard_procs_and_functions(self):
        rev = services.get_revenue_by_branch('2020-01-01', '2030-12-31')
        self.assertIsInstance(rev, list)

        near = services.get_customers_near_next_rank(500)
        self.assertIsInstance(near, list)

        empty_near = services.get_customers_near_next_rank(0)
        self.assertEqual(empty_near, [])

        self.assertEqual(services.calc_order_discount(9999999), -1)

    def test_triggers_r1_r2_r6_block_cross_branch_assignments(self):
        # Employee #2 is in branch 1; Manager #4 is in branch 2 -> R1 violation
        with self.assertRaises(SQLBusinessError):
            services.update_employee_supervisor(user_id=2, supervisor_id=4)

        # Employee #2 is in branch 1; Table #4 is in branch 2 -> R2 violation
        with self.assertRaises(SQLBusinessError):
            services.assign_employee_table(user_id=2, table_id=4)

        # Find a shift in branch 2 (or another branch != 1) and test R6
        shifts = services.list_shifts()
        other_shift = next((s for s in shifts if s['branch_id'] != 1), None)
        if other_shift:
            with self.assertRaises(SQLBusinessError):
                services.assign_employee_shift(user_id=2, shift_id=other_shift['shift_id'])
