import contextlib
import io
import uuid

from django.test import Client, TestCase
from django.urls import reverse

from apps.sqlserver import services
from apps.sqlserver.db import SQLBusinessError, execute_dml, query_one, query_scalar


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

    def test_create_employee_and_customer_with_new_users_schema(self):
        suffix = str(uuid.uuid4().int % 10000000).zfill(7)
        emp_phone = f'098{suffix}'
        cust_phone = f'097{suffix}'
        emp_uid = None
        cust_uid = None
        try:
            emp_uid = services.create_employee(
                first_name='Test',
                last_name='Nhân viên',
                phone=emp_phone,
                email=None,
                role='Staff',
                branch_id=1,
                supervisor_id=1,
                password='Staff@1234',
            )
            self.assertGreater(emp_uid, 0)

            cust = services.get_or_register_customer(phone=cust_phone, first_name='Khách', last_name='Test')
            cust_uid = cust['user_id']
            self.assertEqual(cust['phone'], cust_phone)
        finally:
            if emp_uid:
                execute_dml("DELETE FROM dbo.EMPLOYEE WHERE user_id = ?", [emp_uid])
                execute_dml("DELETE FROM dbo.USERS WHERE user_id = ?", [emp_uid])
            if cust_uid:
                execute_dml("DELETE FROM dbo.CUSTOMER WHERE user_id = ?", [cust_uid])
                execute_dml("DELETE FROM dbo.USERS WHERE user_id = ?", [cust_uid])

    def test_every_sql_command_triggers_procs_functions_and_green_logs(self):
        buf = io.StringIO()
        unique_name = f'Món Verify {uuid.uuid4().hex[:6]}'
        pid = None
        temp_session_id = None
        temp_order_id = None
        temp_table_id = None

        with contextlib.redirect_stdout(buf):
            try:
                # 1. sp_Product_Insert (success + duplicate error)
                pid = services.insert_product(name=unique_name, base_price=40000, image='verify.jpg', category_id=1)
                self.assertGreater(pid, 0)
                with self.assertRaises(SQLBusinessError):
                    services.insert_product(name=unique_name, base_price=40000)

                # 2. sp_Product_Update (success + >50% error)
                services.update_product(product_id=pid, name=unique_name + ' B', base_price=50000, image='verify.png')
                with self.assertRaises(SQLBusinessError):
                    services.update_product(product_id=pid, name=unique_name + ' B', base_price=120000)

                # 3. sp_Product_Delete (HARD_DELETE)
                del_res = services.delete_product(pid)
                self.assertEqual(del_res['delete_type'], 'HARD_DELETE')
                pid = None

                # 4. sp_Product_Search
                srch = services.search_products(keyword='Lẩu')
                self.assertTrue(len(srch) >= 1)

                # 5. sp_Dashboard_RevenueByBranch
                rev = services.get_revenue_by_branch('2020-01-01', '2030-12-31')
                self.assertTrue(len(rev) >= 1)

                # 6. fn_CalcOrderDiscount
                valid_order = query_one("SELECT TOP 1 order_id FROM dbo.ORDERS ORDER BY order_id ASC")
                if valid_order:
                    disc = services.calc_order_discount(valid_order['order_id'])
                    self.assertGreaterEqual(disc, 0)
                self.assertEqual(services.calc_order_discount(-999), -1)

                # 7. fn_CustomersNearNextRank
                _ = services.get_customers_near_next_rank(500)
                self.assertEqual(services.get_customers_near_next_rank(0), [])

                # 8. R1 trg_Employee_CheckSupervisor
                with self.assertRaises(SQLBusinessError):
                    services.update_employee_supervisor(user_id=2, supervisor_id=4)

                # 9. R2 trg_EmployeeTable_CheckBranch
                with self.assertRaises(SQLBusinessError):
                    services.assign_employee_table(user_id=2, table_id=4)

                # 10. R3 UX_DINING_SESSION_active_table (second Active session on same table blocked)
                avail_tbl = query_one(
                    "SELECT TOP 1 dt.table_id FROM dbo.DINING_TABLE dt "
                    "WHERE dt.branch_id = 1 AND dt.status = 'Available' "
                    "AND NOT EXISTS (SELECT 1 FROM dbo.DINING_SESSION ds WHERE ds.table_id = dt.table_id AND ds.status = 'Active')"
                )
                self.assertIsNotNone(avail_tbl)
                temp_table_id = avail_tbl['table_id']
                cust_row = query_one("SELECT TOP 1 user_id, loyalty_points FROM dbo.CUSTOMER ORDER BY user_id ASC")
                self.assertIsNotNone(cust_row)
                cust_id = cust_row['user_id']
                orig_points = int(cust_row['loyalty_points'] or 0)

                sess = services.open_or_get_active_session(temp_table_id, customer_id=cust_id)
                temp_session_id = sess['session_id']
                with self.assertRaises(SQLBusinessError):
                    execute_dml(
                        "INSERT INTO dbo.DINING_SESSION (status, table_id, customer_id) VALUES ('Active', ?, ?)",
                        [temp_table_id, cust_id],
                    )

                # 11. R4 trg_Orders_CheckActiveSession (order on Completed session blocked)
                comp_sess = query_one("SELECT TOP 1 session_id FROM dbo.DINING_SESSION WHERE status = 'Completed'")
                if comp_sess:
                    with self.assertRaises(SQLBusinessError):
                        execute_dml(
                            "INSERT INTO dbo.ORDERS (status, session_id, promotion_id, total_amount) VALUES ('Pending', ?, NULL, 0)",
                            [comp_sess['session_id']],
                        )

                # 12. Trigger 2.2.1 trg_Orders_CheckPromotion (guest session with promo blocked)
                promo = query_one(
                    "SELECT TOP 1 p.promotion_id FROM dbo.PROMOTION p "
                    "JOIN dbo.PROMOTION_BRANCH pb ON pb.promotion_id = p.promotion_id "
                    "WHERE pb.branch_id = 1 AND CAST(GETDATE() AS DATE) BETWEEN p.start_date AND p.end_date"
                )
                if promo:
                    execute_dml("UPDATE dbo.DINING_SESSION SET customer_id = NULL WHERE session_id = ?", [temp_session_id])
                    try:
                        with self.assertRaises(SQLBusinessError):
                            execute_dml(
                                "INSERT INTO dbo.ORDERS (status, session_id, promotion_id, total_amount) VALUES ('Pending', ?, ?, 0)",
                                [temp_session_id, promo['promotion_id']],
                            )
                    finally:
                        execute_dml("UPDATE dbo.DINING_SESSION SET customer_id = ? WHERE session_id = ?", [cust_id, temp_session_id])

                # 13 & 14. Trigger 2.2.2 (OrderDetail_TotalAmount + Orders_LoyaltyPoints) & R5 (OrderDetail_ValidateItem)
                prod_row = query_one(
                    "SELECT TOP 1 p.product_id, p.base_price FROM dbo.PRODUCT p "
                    "JOIN dbo.BRANCH_PRODUCT bp ON bp.product_id = p.product_id AND bp.branch_id = 1 "
                    "JOIN dbo.CATEGORY_PRODUCT cp ON cp.product_id = p.product_id "
                    "JOIN dbo.CATEGORY c ON c.category_id = cp.category_id AND c.is_available = 1 "
                    "WHERE p.is_active = 1 AND bp.stock_available >= 2 ORDER BY p.product_id ASC"
                )
                self.assertIsNotNone(prod_row)
                created = services.create_order_with_items(
                    table_id=temp_table_id,
                    items=[{'product_id': prod_row['product_id'], 'quantity': 2, 'variants': []}],
                    customer_id=cust_id,
                    promotion_id=None,
                )
                temp_order_id = created['order']['order_id']
                self.assertEqual(int(created['order']['total_amount']), int(prod_row['base_price']) * 2)

                # R5 violation: wrong price_at_time
                with self.assertRaises(SQLBusinessError):
                    execute_dml(
                        "INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id) VALUES (?, 99, 1, 1, ?)",
                        [temp_order_id, prod_row['product_id']],
                    )

                # 2.2.2 Paid trigger recalculates CUSTOMER.loyalty_points
                services.update_order_status(temp_order_id, 'Paid')
                new_pts = int(query_scalar("SELECT loyalty_points FROM dbo.CUSTOMER WHERE user_id = ?", [cust_id]) or 0)
                self.assertGreaterEqual(new_pts, orig_points)

                # 15. R6 trg_EmployeeShift_CheckBranch
                shifts = services.list_shifts()
                other_shift = next((s for s in shifts if s['branch_id'] != 1), None)
                if other_shift:
                    with self.assertRaises(SQLBusinessError):
                        services.assign_employee_shift(user_id=2, shift_id=other_shift['shift_id'])
            finally:
                if pid:
                    try:
                        services.delete_product(pid)
                    except Exception:
                        pass
                if temp_order_id:
                    execute_dml("DELETE FROM dbo.ORDER_DETAIL_VARIANT WHERE order_id = ?", [temp_order_id])
                    execute_dml("DELETE FROM dbo.ORDER_DETAIL WHERE order_id = ?", [temp_order_id])
                    execute_dml("DELETE FROM dbo.ORDERS WHERE order_id = ?", [temp_order_id])
                if temp_session_id:
                    execute_dml("DELETE FROM dbo.DINING_SESSION WHERE session_id = ?", [temp_session_id])
                if temp_table_id:
                    execute_dml("UPDATE dbo.DINING_TABLE SET status = 'Available' WHERE table_id = ?", [temp_table_id])

        logs = buf.getvalue()
        self.assertIn('\033[92m[SQL PROC] EXEC dbo.sp_Product_Insert', logs)
        self.assertIn('\033[92m[SQL PROC] EXEC dbo.sp_Product_Update', logs)
        self.assertIn('\033[92m[SQL PROC] EXEC dbo.sp_Product_Delete', logs)
        self.assertIn('\033[92m[SQL PROC] EXEC dbo.sp_Product_Search', logs)
        self.assertIn('\033[92m[SQL PROC] EXEC dbo.sp_Dashboard_RevenueByBranch', logs)
        self.assertIn('\033[92m[SQL FUNC] SELECT dbo.fn_CalcOrderDiscount', logs)
        self.assertIn('\033[92m[SQL FUNC] SELECT customer_id', logs)
        self.assertIn('SQL DML + TRIGGER (R1: trg_Employee_CheckSupervisor)', logs)
        self.assertIn('SQL DML + TRIGGER (R2: trg_EmployeeTable_CheckBranch)', logs)
        self.assertIn('SQL DML + TRIGGER (R3: UX_DINING_SESSION_active_table)', logs)
        self.assertIn('SQL DML + TRIGGER (R4/2.2.1/2.2.2: trg_Orders_*)', logs)
        self.assertIn('SQL DML + TRIGGER (R5/2.2.2: trg_OrderDetail_*)', logs)
        self.assertIn('SQL DML + TRIGGER (R6: trg_EmployeeShift_CheckBranch)', logs)
        self.assertIn('[SQL TRIGGER/PROC MSG]', logs)
