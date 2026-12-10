"""Repository and business service layer backed directly by MS SQL Server (RestaurantChainDB)."""
from datetime import date
from decimal import Decimal
from typing import Any

from apps.sqlserver.db import exec_proc, execute_dml, get_conn, query_all, query_one, query_scalar


# ---------------------------------------------------------------------------
# Branches, Cities & Categories
# ---------------------------------------------------------------------------

def list_branches() -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT b.branch_id, b.name, b.building_number, b.street, b.city, b.manager_id,
               u.last_name + N' ' + u.first_name AS manager_name, u.phone AS manager_phone
        FROM dbo.BRANCH b
        LEFT JOIN dbo.USERS u ON u.user_id = b.manager_id
        ORDER BY b.branch_id ASC
        """
    )


def list_cities() -> list[str]:
    rows = query_all("SELECT DISTINCT city FROM dbo.BRANCH WHERE city IS NOT NULL ORDER BY city ASC")
    return [r['city'] for r in rows]


def list_categories(only_available: bool = False) -> list[dict[str, Any]]:
    where = "WHERE is_available = 1" if only_available else ""
    return query_all(
        f"SELECT category_id, name, is_available FROM dbo.CATEGORY {where} ORDER BY category_id ASC"
    )


# ---------------------------------------------------------------------------
# Screen 3.1: Menu Management (CRUD PRODUCT via sp_Product_*)
# ---------------------------------------------------------------------------

def list_products(
    keyword: str = '',
    sort_by: str = 'product_id',
    sort_dir: str = 'ASC',
    include_inactive: bool = True,
) -> list[dict[str, Any]]:
    allowed_sort = {
        'product_id': 'p.product_id',
        'name': 'p.name',
        'price': 'p.base_price',
        'status': 'p.is_active',
    }
    order_col = allowed_sort.get(sort_by, 'p.product_id')
    order_dir = 'DESC' if str(sort_dir).upper() == 'DESC' else 'ASC'

    where_clauses = []
    params: list[Any] = []
    if not include_inactive:
        where_clauses.append("p.is_active = 1")
    if keyword and keyword.strip():
        where_clauses.append("p.name LIKE N'%' + ? + N'%'")
        params.append(keyword.strip())

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
    order_clause = (
        f"{order_col} {order_dir}"
        if order_col == 'p.product_id'
        else f"{order_col} {order_dir}, p.product_id ASC"
    )

    return query_all(
        f"""
        SELECT
            p.product_id,
            p.name,
            p.base_price,
            p.image,
            p.is_active,
            ISNULL((
                SELECT STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY c.name)
                FROM dbo.CATEGORY_PRODUCT cp
                JOIN dbo.CATEGORY c ON c.category_id = cp.category_id
                WHERE cp.product_id = p.product_id
            ), N'') AS categories,
            ISNULL((
                SELECT SUM(bp.stock_available)
                FROM dbo.BRANCH_PRODUCT bp
                WHERE bp.product_id = p.product_id
            ), 0) AS total_stock
        FROM dbo.PRODUCT p
        {where_sql}
        ORDER BY {order_clause}
        """,
        params,
    )


def get_product_detail(product_id: int) -> dict[str, Any] | None:
    product = query_one(
        """
        SELECT product_id, name, base_price, image, is_active
        FROM dbo.PRODUCT
        WHERE product_id = ?
        """,
        [product_id],
    )
    if not product:
        return None

    product['categories'] = query_all(
        """
        SELECT c.category_id, c.name, c.is_available
        FROM dbo.CATEGORY_PRODUCT cp
        JOIN dbo.CATEGORY c ON c.category_id = cp.category_id
        WHERE cp.product_id = ?
        ORDER BY c.name
        """,
        [product_id],
    )
    product['branch_stocks'] = query_all(
        """
        SELECT b.branch_id, b.name AS branch_name, ISNULL(bp.stock_available, 0) AS stock_available
        FROM dbo.BRANCH b
        LEFT JOIN dbo.BRANCH_PRODUCT bp ON bp.branch_id = b.branch_id AND bp.product_id = ?
        ORDER BY b.branch_id
        """,
        [product_id],
    )
    product['options'] = query_all(
        """
        SELECT po.product_option_id, po.name AS option_name,
               pv.product_variant_id, pv.name AS variant_name
        FROM dbo.PRODUCT_APPLIED_OPTION pao
        JOIN dbo.PRODUCT_OPTION po ON po.product_option_id = pao.product_option_id
        LEFT JOIN dbo.PRODUCT_VARIANT pv ON pv.product_option_id = po.product_option_id
        WHERE pao.product_id = ?
        ORDER BY po.product_option_id, pv.product_variant_id
        """,
        [product_id],
    )
    return product


def insert_product(
    name: str,
    base_price: Decimal | float | int,
    image: str | None = None,
    category_id: int | None = None,
) -> int:
    rows = exec_proc(
        "EXEC dbo.sp_Product_Insert @name=?, @base_price=?, @image=?, @category_id=?",
        [name, base_price, image or None, category_id],
    )
    return int(rows[0]['product_id']) if rows else 0


def update_product(
    product_id: int,
    name: str,
    base_price: Decimal | float | int,
    image: str | None = None,
) -> dict[str, Any] | None:
    rows = exec_proc(
        "EXEC dbo.sp_Product_Update @product_id=?, @name=?, @base_price=?, @image=?",
        [product_id, name, base_price, image or None],
    )
    return rows[0] if rows else None


def delete_product(product_id: int) -> dict[str, Any]:
    rows = exec_proc("EXEC dbo.sp_Product_Delete @product_id=?", [product_id])
    return rows[0] if rows else {'delete_type': 'UNKNOWN', 'product_id': product_id, 'message': 'Đã xử lý.'}


def upsert_branch_stock(branch_id: int, product_id: int, stock_available: int) -> None:
    updated = execute_dml(
        "UPDATE dbo.BRANCH_PRODUCT SET stock_available = ? WHERE branch_id = ? AND product_id = ?",
        [stock_available, branch_id, product_id],
    )
    if updated == 0:
        execute_dml(
            "INSERT INTO dbo.BRANCH_PRODUCT (branch_id, product_id, stock_available) VALUES (?, ?, ?)",
            [branch_id, product_id, stock_available],
        )


# ---------------------------------------------------------------------------
# Screen 3.2: Advanced Product Search (sp_Product_Search)
# ---------------------------------------------------------------------------

def search_products(
    keyword: str | None = None,
    category_name: str | None = None,
    branch_id: int | None = None,
    min_price: Decimal | None = None,
    max_price: Decimal | None = None,
    sort_by: str = 'name',
    sort_dir: str = 'ASC',
) -> list[dict[str, Any]]:
    allowed_sort = {'name', 'price', 'stock'}
    clean_sort_by = sort_by if sort_by in allowed_sort else 'name'
    clean_sort_dir = 'DESC' if str(sort_dir).upper() == 'DESC' else 'ASC'

    rows = exec_proc(
        "EXEC dbo.sp_Product_Search @keyword=?, @category_name=?, @branch_id=?, @min_price=?, @max_price=?, @sort_by=?, @sort_dir=?",
        [
            keyword.strip() if keyword and keyword.strip() else None,
            category_name.strip() if category_name and category_name.strip() else None,
            branch_id,
            min_price,
            max_price,
            clean_sort_by,
            clean_sort_dir,
        ],
    )
    if rows and 'categories' not in rows[0]:
        pids = [r['product_id'] for r in rows]
        placeholders = ','.join('?' for _ in pids)
        cat_rows = query_all(
            f"""
            SELECT cp.product_id,
                   STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY c.name) AS categories
            FROM dbo.CATEGORY_PRODUCT cp
            INNER JOIN dbo.CATEGORY c ON c.category_id = cp.category_id
            WHERE c.is_available = 1 AND cp.product_id IN ({placeholders})
            GROUP BY cp.product_id
            """,
            pids,
        )
        cat_map = {c['product_id']: c['categories'] for c in cat_rows}
        for r in rows:
            r['categories'] = cat_map.get(r['product_id'], '')
    return rows


# ---------------------------------------------------------------------------
# Screen 3.3: Dashboard Revenue, Rank & Discount Functions
# ---------------------------------------------------------------------------

def get_revenue_by_branch(
    from_date: date | str,
    to_date: date | str,
    city: str | None = None,
    min_revenue: Decimal | int = 0,
) -> list[dict[str, Any]]:
    return exec_proc(
        "EXEC dbo.sp_Dashboard_RevenueByBranch @from_date=?, @to_date=?, @city=?, @min_revenue=?",
        [
            str(from_date),
            str(to_date),
            city.strip() if city and city.strip() else None,
            min_revenue or 0,
        ],
    )


def get_customers_near_next_rank(max_points_needed: int = 50) -> list[dict[str, Any]]:
    return query_all(
        """
        SELECT customer_id, full_name, phone, loyalty_points, current_rank, next_rank, points_needed
        FROM dbo.fn_CustomersNearNextRank(?)
        ORDER BY points_needed ASC, customer_id ASC
        """,
        [max_points_needed],
    )


def calc_order_discount(order_id: int) -> Decimal:
    val = query_scalar("SELECT dbo.fn_CalcOrderDiscount(?)", [order_id])
    return Decimal(str(val)) if val is not None else Decimal('-1')


# ---------------------------------------------------------------------------
# Phase 6: Tables, Sessions, Promotions, Orders, Customers, Staff & Shifts
# ---------------------------------------------------------------------------

def list_tables(branch_id: int | None = None) -> list[dict[str, Any]]:
    where = "WHERE dt.branch_id = ?" if branch_id else ""
    params = [branch_id] if branch_id else []
    return query_all(
        f"""
        SELECT
            dt.table_id, dt.name, dt.status, dt.qrcode, dt.branch_id,
            b.name AS branch_name,
            ds.session_id AS active_session_id,
            ds.customer_id AS active_customer_id,
            u.phone AS active_customer_phone,
            (
                SELECT COUNT(*)
                FROM dbo.ORDERS o
                WHERE o.session_id = ds.session_id AND o.status = 'Pending'
            ) AS pending_orders_count,
            ISNULL((
                SELECT SUM(o.total_amount)
                FROM dbo.ORDERS o
                WHERE o.session_id = ds.session_id AND o.status = 'Pending'
            ), 0) AS pending_total_amount
        FROM dbo.DINING_TABLE dt
        JOIN dbo.BRANCH b ON b.branch_id = dt.branch_id
        LEFT JOIN dbo.DINING_SESSION ds ON ds.table_id = dt.table_id AND ds.status = 'Active'
        LEFT JOIN dbo.USERS u ON u.user_id = ds.customer_id
        {where}
        ORDER BY dt.branch_id ASC, dt.table_id ASC
        """,
        params,
    )


def get_table_by_qr_or_id(qrcode: str | None = None, table_id: int | None = None) -> dict[str, Any] | None:
    if qrcode:
        row = query_one(
            """
            SELECT dt.table_id, dt.name, dt.status, dt.qrcode, dt.branch_id, b.name AS branch_name
            FROM dbo.DINING_TABLE dt
            JOIN dbo.BRANCH b ON b.branch_id = dt.branch_id
            WHERE dt.qrcode = ?
            """,
            [qrcode.strip()],
        )
        if row:
            return row
    if table_id:
        return query_one(
            """
            SELECT dt.table_id, dt.name, dt.status, dt.qrcode, dt.branch_id, b.name AS branch_name
            FROM dbo.DINING_TABLE dt
            JOIN dbo.BRANCH b ON b.branch_id = dt.branch_id
            WHERE dt.table_id = ?
            """,
            [table_id],
        )
    return query_one(
        """
        SELECT TOP 1 dt.table_id, dt.name, dt.status, dt.qrcode, dt.branch_id, b.name AS branch_name
        FROM dbo.DINING_TABLE dt
        JOIN dbo.BRANCH b ON b.branch_id = dt.branch_id
        ORDER BY dt.table_id ASC
        """
    )


def update_table_status(table_id: int, status: str) -> None:
    execute_dml("UPDATE dbo.DINING_TABLE SET status = ? WHERE table_id = ?", [status, table_id])


def get_active_session(table_id: int) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT ds.session_id, ds.status, ds.table_id, ds.customer_id,
               u.phone AS customer_phone, u.last_name + N' ' + u.first_name AS customer_name
        FROM dbo.DINING_SESSION ds
        LEFT JOIN dbo.USERS u ON u.user_id = ds.customer_id
        WHERE ds.table_id = ? AND ds.status = 'Active'
        """,
        [table_id],
    )


def open_or_get_active_session(table_id: int, customer_id: int | None = None) -> dict[str, Any]:
    existing = get_active_session(table_id)
    if existing:
        if customer_id and existing['customer_id'] != customer_id:
            execute_dml(
                "UPDATE dbo.DINING_SESSION SET customer_id = ? WHERE session_id = ?",
                [customer_id, existing['session_id']],
            )
            existing = get_active_session(table_id)
        return existing  # type: ignore[return-value]

    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO dbo.DINING_SESSION (status, table_id, customer_id) VALUES ('Active', ?, ?)",
            [table_id, customer_id],
        )
        cur.execute("UPDATE dbo.DINING_TABLE SET status = 'Occupied' WHERE table_id = ?", [table_id])
    return get_active_session(table_id)  # type: ignore[return-value]


def close_session(session_id: int, new_status: str = 'Completed') -> None:
    session = query_one("SELECT table_id FROM dbo.DINING_SESSION WHERE session_id = ?", [session_id])
    execute_dml("UPDATE dbo.DINING_SESSION SET status = ? WHERE session_id = ?", [new_status, session_id])
    if session:
        execute_dml("UPDATE dbo.DINING_TABLE SET status = 'Available' WHERE table_id = ?", [session['table_id']])


def get_customer_by_phone(phone: str) -> dict[str, Any] | None:
    return query_one(
        """
        SELECT u.user_id, u.first_name, u.last_name, u.phone, u.email,
               c.loyalty_points, c.rank_id, r.name AS rank_name
        FROM dbo.USERS u
        JOIN dbo.CUSTOMER c ON c.user_id = u.user_id
        JOIN dbo.[RANK] r ON r.rank_id = c.rank_id
        WHERE u.phone = ?
        """,
        [phone.strip()],
    )


def list_ranks() -> list[dict[str, Any]]:
    return query_all("SELECT rank_id, name, min_points FROM dbo.[RANK] ORDER BY min_points ASC")


def list_customers(keyword: str = '', rank_id: int | None = None) -> list[dict[str, Any]]:
    where_clauses = []
    params: list[Any] = []
    if keyword and keyword.strip():
        kw = keyword.strip()
        where_clauses.append("(u.phone LIKE '%' + ? + '%' OR (u.last_name + N' ' + u.first_name) LIKE N'%' + ? + N'%')")
        params.extend([kw, kw])
    if rank_id:
        where_clauses.append("c.rank_id = ?")
        params.append(rank_id)
    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    return query_all(
        f"""
        SELECT
            c.user_id,
            u.first_name,
            u.last_name,
            u.last_name + N' ' + u.first_name AS full_name,
            u.phone,
            u.email,
            c.loyalty_points,
            c.rank_id,
            r.name AS rank_name,
            COUNT(DISTINCT CASE WHEN o.status = 'Paid' THEN o.order_id END) AS paid_order_count,
            ISNULL(SUM(CASE WHEN o.status = 'Paid' THEN o.total_amount ELSE 0 END), 0) AS total_spent,
            MAX(o.created_at) AS last_order_at
        FROM dbo.CUSTOMER c
        JOIN dbo.USERS u ON u.user_id = c.user_id
        JOIN dbo.[RANK] r ON r.rank_id = c.rank_id
        LEFT JOIN dbo.DINING_SESSION ds ON ds.customer_id = c.user_id
        LEFT JOIN dbo.ORDERS o ON o.session_id = ds.session_id
        {where_sql}
        GROUP BY c.user_id, u.first_name, u.last_name, u.phone, u.email, c.loyalty_points, c.rank_id, r.name
        ORDER BY c.loyalty_points DESC, c.user_id ASC
        """,
        params,
    )


def adjust_customer_points(user_id: int, delta_points: int) -> None:
    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute("SELECT loyalty_points FROM dbo.CUSTOMER WHERE user_id = ?", [user_id])
        row = cur.fetchone()
        if not row:
            return
        new_points = max(0, int(row[0] or 0) + int(delta_points))
        cur.execute(
            "SELECT TOP 1 rank_id FROM dbo.[RANK] WHERE min_points <= ? ORDER BY min_points DESC",
            [new_points],
        )
        rank_row = cur.fetchone()
        new_rank_id = int(rank_row[0]) if rank_row else 1
        cur.execute(
            "UPDATE dbo.CUSTOMER SET loyalty_points = ?, rank_id = ? WHERE user_id = ?",
            [new_points, new_rank_id, user_id],
        )


def get_or_register_customer(
    phone: str,
    first_name: str = 'Khách',
    last_name: str = 'Mới',
    email: str | None = None,
    password: str | None = None,
) -> dict[str, Any]:
    clean_phone = phone.strip()
    existing = get_customer_by_phone(clean_phone)
    if existing:
        return existing
    clean_email = (email or '').strip() or f'{clean_phone}@membau.vn'
    clean_password = (password or '').strip() or 'Membau@123'
    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute("SELECT user_id FROM dbo.USERS WHERE phone = ?", [clean_phone])
        row = cur.fetchone()
        if row:
            user_id = int(row[0])
        else:
            cur.execute(
                "INSERT INTO dbo.USERS (first_name, last_name, phone, email, password) "
                "OUTPUT INSERTED.user_id VALUES (?, ?, ?, ?, ?)",
                [
                    first_name.strip() or 'Khách',
                    last_name.strip() or 'Mới',
                    clean_phone,
                    clean_email,
                    clean_password,
                ],
            )
            user_id = int(cur.fetchone()[0])
        cur.execute("SELECT TOP 1 rank_id FROM dbo.[RANK] ORDER BY min_points ASC")
        rank_id = int(cur.fetchone()[0])
        cur.execute(
            "INSERT INTO dbo.CUSTOMER (user_id, loyalty_points, rank_id) VALUES (?, 0, ?)",
            [user_id, rank_id],
        )
    return get_customer_by_phone(clean_phone)  # type: ignore[return-value]


def get_qr_menu_for_branch(branch_id: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    categories = list_categories(only_available=True)
    products = query_all(
        """
        SELECT
            p.product_id, p.name, p.base_price, p.image,
            ISNULL(bp.stock_available, 0) AS stock_available,
            (
                SELECT TOP 1 cp.category_id
                FROM dbo.CATEGORY_PRODUCT cp
                JOIN dbo.CATEGORY c ON c.category_id = cp.category_id
                WHERE cp.product_id = p.product_id AND c.is_available = 1
                ORDER BY cp.category_id ASC
            ) AS category_id
        FROM dbo.PRODUCT p
        LEFT JOIN dbo.BRANCH_PRODUCT bp ON bp.product_id = p.product_id AND bp.branch_id = ?
        WHERE p.is_active = 1
        ORDER BY p.product_id ASC
        """,
        [branch_id],
    )
    options_rows = query_all(
        """
        SELECT pao.product_id, po.product_option_id, po.name AS option_name,
               pv.product_variant_id, pv.name AS variant_name
        FROM dbo.PRODUCT_APPLIED_OPTION pao
        JOIN dbo.PRODUCT_OPTION po ON po.product_option_id = pao.product_option_id
        JOIN dbo.PRODUCT_VARIANT pv ON pv.product_option_id = po.product_option_id
        ORDER BY pao.product_id, po.product_option_id, pv.product_variant_id
        """
    )
    options_by_product: dict[int, dict[int, dict[str, Any]]] = {}
    for r in options_rows:
        pid = r['product_id']
        oid = r['product_option_id']
        p_opts = options_by_product.setdefault(pid, {})
        opt = p_opts.setdefault(oid, {'id': oid, 'name': r['option_name'], 'variants': []})
        opt['variants'].append({'id': r['product_variant_id'], 'name': r['variant_name']})

    for p in products:
        p['options'] = list(options_by_product.get(p['product_id'], {}).values())
    return categories, products


def list_promotions_for_branch(branch_id: int | None = None, rank_id: int | None = None) -> list[dict[str, Any]]:
    if branch_id:
        rows = query_all(
            """
            SELECT pr.promotion_id, pr.name, pr.condition, pr.start_date, pr.end_date,
                   ISNULL(rk.discount_percent, 0) AS discount_percent,
                   ISNULL(rk.max_discount, 0) AS max_discount,
                   ISNULL(rk.bonus_points, 0) AS bonus_points
            FROM dbo.PROMOTION pr
            JOIN dbo.PROMOTION_BRANCH pb ON pb.promotion_id = pr.promotion_id
            LEFT JOIN dbo.PROMOTION_RANK rk ON rk.promotion_id = pr.promotion_id AND rk.rank_id = ?
            WHERE pb.branch_id = ?
              AND CAST(GETDATE() AS DATE) BETWEEN pr.start_date AND pr.end_date
            ORDER BY pr.promotion_id ASC
            """,
            [rank_id or 1, branch_id],
        )
        return rows
    return query_all(
        """
        SELECT promotion_id, name, condition, start_date, end_date
        FROM dbo.PROMOTION
        ORDER BY promotion_id DESC
        """
    )


def create_order_with_items(
    table_id: int,
    items: list[dict[str, Any]],
    customer_id: int | None = None,
    promotion_id: int | None = None,
) -> dict[str, Any]:
    """
    Create ORDERS + ORDER_DETAIL + ORDER_DETAIL_VARIANT in one transaction.
    Triggers R4, 2.2.1, R5, and 2.2.2 execute automatically in SQL Server.
    """
    session = open_or_get_active_session(table_id, customer_id=customer_id)
    session_id = session['session_id']

    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute(
            "SET NOCOUNT ON; "
            "INSERT INTO dbo.ORDERS (status, session_id, promotion_id, total_amount) "
            "VALUES ('Pending', ?, ?, 0); "
            "SELECT CAST(SCOPE_IDENTITY() AS INT);",
            [session_id, promotion_id],
        )
        order_id = int(cur.fetchone()[0])

        for idx, item in enumerate(items, start=1):
            product_id = int(item['product_id'])
            quantity = int(item['quantity'])
            cur.execute("SELECT base_price FROM dbo.PRODUCT WHERE product_id = ?", [product_id])
            price_row = cur.fetchone()
            price_at_time = Decimal(str(price_row[0])) if price_row else Decimal('0')

            cur.execute(
                """
                INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
                VALUES (?, ?, ?, ?, ?)
                """,
                [order_id, idx, quantity, price_at_time, product_id],
            )
            for opt_id, var_id in item.get('variants', []):
                cur.execute(
                    """
                    INSERT INTO dbo.ORDER_DETAIL_VARIANT (order_id, orderdetail_id, product_option_id, product_variant_id)
                    VALUES (?, ?, ?, ?)
                    """,
                    [order_id, idx, int(opt_id), int(var_id)],
                )

    discount = calc_order_discount(order_id)
    order_row = query_one(
        "SELECT order_id, status, total_amount, promotion_id, session_id FROM dbo.ORDERS WHERE order_id = ?",
        [order_id],
    )
    return {
        'order': order_row,
        'discount_amount': max(Decimal('0'), discount),
    }


def get_orders_for_session(session_id: int) -> list[dict[str, Any]]:
    orders = query_all(
        """
        SELECT o.order_id, o.status, o.created_at, o.session_id, o.promotion_id, o.total_amount,
               p.name AS promotion_name,
               dbo.fn_CalcOrderDiscount(o.order_id) AS discount_amount
        FROM dbo.ORDERS o
        LEFT JOIN dbo.PROMOTION p ON p.promotion_id = o.promotion_id
        WHERE o.session_id = ?
        ORDER BY o.order_id DESC
        """,
        [session_id],
    )
    for o in orders:
        o['items'] = query_all(
            """
            SELECT od.orderdetail_id, od.product_id, pr.name AS product_name,
                   od.quantity, od.price_at_time, od.subtotal
            FROM dbo.ORDER_DETAIL od
            JOIN dbo.PRODUCT pr ON pr.product_id = od.product_id
            WHERE od.order_id = ?
            ORDER BY od.orderdetail_id ASC
            """,
            [o['order_id']],
        )
        o['final_amount'] = max(Decimal('0'), Decimal(str(o['total_amount'])) - max(Decimal('0'), Decimal(str(o['discount_amount']))))
    return orders


def list_orders(status_filter: str = '', branch_id: int | None = None) -> list[dict[str, Any]]:
    where_clauses = []
    params: list[Any] = []
    if status_filter:
        where_clauses.append("o.status = ?")
        params.append(status_filter)
    if branch_id:
        where_clauses.append("dt.branch_id = ?")
        params.append(branch_id)
    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    orders = query_all(
        f"""
        SELECT TOP 50
            o.order_id, o.status, o.created_at, o.total_amount, o.promotion_id,
            pr.name AS promotion_name,
            ds.session_id, dt.table_id, dt.name AS table_name,
            b.branch_id, b.name AS branch_name,
            u.phone AS customer_phone,
            dbo.fn_CalcOrderDiscount(o.order_id) AS discount_amount
        FROM dbo.ORDERS o
        JOIN dbo.DINING_SESSION ds ON ds.session_id = o.session_id
        JOIN dbo.DINING_TABLE dt ON dt.table_id = ds.table_id
        JOIN dbo.BRANCH b ON b.branch_id = dt.branch_id
        LEFT JOIN dbo.USERS u ON u.user_id = ds.customer_id
        LEFT JOIN dbo.PROMOTION pr ON pr.promotion_id = o.promotion_id
        {where_sql}
        ORDER BY o.order_id DESC
        """,
        params,
    )
    for o in orders:
        disc = Decimal(str(o['discount_amount'])) if o['discount_amount'] is not None else Decimal('0')
        o['discount_amount'] = max(Decimal('0'), disc)
        o['final_amount'] = max(Decimal('0'), Decimal(str(o['total_amount'])) - o['discount_amount'])
    return orders


def update_order_status(order_id: int, new_status: str) -> None:
    """Update ORDERS.status ('Paid' triggers trg_Orders_LoyaltyPoints to award points to CUSTOMER)."""
    execute_dml("UPDATE dbo.ORDERS SET status = ? WHERE order_id = ?", [new_status, order_id])


# ---------------------------------------------------------------------------
# Staff, Table Assignment (R1, R2) & Shifts (R6)
# ---------------------------------------------------------------------------

def list_employees() -> list[dict[str, Any]]:
    employees = query_all(
        """
        SELECT
            e.user_id, u.first_name, u.last_name, u.phone, u.email,
            e.role, e.status, e.branch_id, b.name AS branch_name,
            e.supervisor_id,
            sup.last_name + N' ' + sup.first_name AS supervisor_name
        FROM dbo.EMPLOYEE e
        JOIN dbo.USERS u ON u.user_id = e.user_id
        JOIN dbo.BRANCH b ON b.branch_id = e.branch_id
        LEFT JOIN dbo.USERS sup ON sup.user_id = e.supervisor_id
        ORDER BY e.branch_id ASC, e.user_id ASC
        """
    )
    for emp in employees:
        emp['assigned_tables'] = query_all(
            """
            SELECT dt.table_id, dt.name, dt.branch_id
            FROM dbo.EMPLOYEE_TABLE et
            JOIN dbo.DINING_TABLE dt ON dt.table_id = et.table_id
            WHERE et.user_id = ?
            ORDER BY dt.table_id
            """,
            [emp['user_id']],
        )
    return employees


def create_employee(
    first_name: str,
    last_name: str,
    phone: str,
    email: str | None,
    role: str,
    branch_id: int,
    supervisor_id: int | None = None,
    password: str | None = None,
) -> int:
    clean_phone = phone.strip()
    clean_email = (email or '').strip() or f'{clean_phone}@membau.vn'
    clean_password = (password or '').strip() or 'Membau@123'
    with get_conn(autocommit=False) as conn:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO dbo.USERS (first_name, last_name, phone, email, password) "
            "OUTPUT INSERTED.user_id VALUES (?, ?, ?, ?, ?)",
            [first_name.strip(), last_name.strip(), clean_phone, clean_email, clean_password],
        )
        user_id = int(cur.fetchone()[0])

        # Triggers trg_Employee_CheckSupervisor (R1) if supervisor_id is invalid
        cur.execute(
            "INSERT INTO dbo.EMPLOYEE (user_id, role, status, branch_id, supervisor_id) VALUES (?, ?, 'Active', ?, ?)",
            [user_id, role, branch_id, supervisor_id],
        )
    return user_id


def update_employee_supervisor(user_id: int, supervisor_id: int | None) -> None:
    execute_dml("UPDATE dbo.EMPLOYEE SET supervisor_id = ? WHERE user_id = ?", [supervisor_id, user_id])


def toggle_employee_status(user_id: int) -> None:
    execute_dml(
        "UPDATE dbo.EMPLOYEE SET status = CASE WHEN status = 'Active' THEN 'Inactive' ELSE 'Active' END WHERE user_id = ?",
        [user_id],
    )


def assign_employee_table(user_id: int, table_id: int) -> None:
    """Triggers trg_EmployeeTable_CheckBranch (R2)."""
    execute_dml("INSERT INTO dbo.EMPLOYEE_TABLE (user_id, table_id) VALUES (?, ?)", [user_id, table_id])


def remove_employee_table(user_id: int, table_id: int) -> None:
    execute_dml("DELETE FROM dbo.EMPLOYEE_TABLE WHERE user_id = ? AND table_id = ?", [user_id, table_id])


def list_shifts() -> list[dict[str, Any]]:
    shifts = query_all(
        """
        SELECT TOP 30 s.shift_id, s.work_date, s.start_time, s.end_time, s.branch_id, b.name AS branch_name
        FROM dbo.SHIFT s
        JOIN dbo.BRANCH b ON b.branch_id = s.branch_id
        ORDER BY s.work_date DESC, s.start_time ASC
        """
    )
    for s in shifts:
        s['employees'] = query_all(
            """
            SELECT u.user_id, u.last_name + N' ' + u.first_name AS full_name, u.phone, e.role
            FROM dbo.EMPLOYEE_SHIFT es
            JOIN dbo.EMPLOYEE e ON e.user_id = es.user_id
            JOIN dbo.USERS u ON u.user_id = e.user_id
            WHERE es.shift_id = ?
            ORDER BY u.user_id
            """,
            [s['shift_id']],
        )
    return shifts


def create_shift(branch_id: int, work_date: str, start_time: str, end_time: str) -> None:
    execute_dml(
        "INSERT INTO dbo.SHIFT (work_date, start_time, end_time, branch_id) VALUES (?, ?, ?, ?)",
        [work_date, start_time, end_time, branch_id],
    )


def assign_employee_shift(user_id: int, shift_id: int) -> None:
    """Triggers trg_EmployeeShift_CheckBranch (R6)."""
    execute_dml("INSERT INTO dbo.EMPLOYEE_SHIFT (user_id, shift_id) VALUES (?, ?)", [user_id, shift_id])


def remove_employee_shift(user_id: int, shift_id: int) -> None:
    execute_dml("DELETE FROM dbo.EMPLOYEE_SHIFT WHERE user_id = ? AND shift_id = ?", [user_id, shift_id])
