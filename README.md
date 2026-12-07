<div align="center">

<h1>🍽️ MemBau — QR Ordering SaaS &amp; RestaurantChainDB</h1>

<p>
  <strong>Nền tảng đặt món qua QR Code đa cửa hàng (Multi-tenant) &amp; Quản trị Chuỗi Nhà Hàng</strong><br/>
  Kết hợp <strong>Django 5.x + Channels (WebSocket)</strong> · <strong>MS SQL Server (24 Bảng · Triggers · Stored Procedures · Functions)</strong> · <strong>Tailwind CSS + Chart.js</strong>
</p>

<p>
  <a href="https://membau.site"><img src="https://img.shields.io/badge/Live%20Demo-membau.site-10A37F?style=flat-square&logo=cloudflare&logoColor=white" alt="Live Demo membau.site" /></a>
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Web-Django%205.x-092E20?style=flat-square&logo=django&logoColor=white" alt="Django 5.x" />
  <img src="https://img.shields.io/badge/Database-MS%20SQL%20Server-CC2927?style=flat-square&logo=microsoftsqlserver&logoColor=white" alt="MS SQL Server" />
  <img src="https://img.shields.io/badge/Driver-pyodbc%20%2B%20ODBC%2018-0078D4?style=flat-square" alt="pyodbc + ODBC 18" />
  <img src="https://img.shields.io/badge/Realtime-Django%20Channels-0C4B33?style=flat-square" alt="Django Channels" />
  <img src="https://img.shields.io/badge/UI-Tailwind%20%2B%20Chart.js-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
</p>

<p>
  <a href="https://membau.site">🌐 Live Demo</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-features">Features</a> •
  <a href="#-database--verification">Database &amp; Tests</a> •
  <a href="#️-installation">Installation</a> •
  <a href="#️-quickstart">Quickstart</a> •
  <a href="#-key-endpoints">Endpoints</a> •
  <a href="#-project-structure">Structure</a>
</p>

</div>

---

**MemBau** (triển khai trực tuyến tại **[https://membau.site](https://membau.site)**) là hệ thống đặt món qua mã QR tại bàn và quản trị vận hành chuỗi nhà hàng theo kiến trúc **Multi-tenant SaaS** kết hợp tầng dữ liệu chuẩn **MS SQL Server (`RestaurantChainDB`)**. Khách hàng quét QR để chọn món, tùy chỉnh biến thể, áp dụng khuyến mãi và tích điểm thành viên trực tiếp trên trình duyệt; nhân viên và quản lý theo dõi đơn hàng, bàn ăn, phân ca, tồn kho và thống kê doanh thu theo thời gian thực.

---

### ⚙️ Installation

Yêu cầu **Python 3.10+**, **MS SQL Server** (đang chạy local hoặc remote) và **ODBC Driver 18 for SQL Server**.

```bash
# 1. Clone repository
git clone <repo-url>
cd membauWebsite

# 2. Tạo & kích hoạt môi trường ảo
python -m venv .venv
.\.venv\Scripts\Activate.ps1       # Windows PowerShell
# source .venv/bin/activate         # Linux / macOS

# 3. Cài đặt thư viện cần thiết (Django, DRF, Channels, pyodbc, openpyxl...)
pip install -r requirements.txt

# 4. Tạo file .env từ mẫu và cấu hình thông số SQL Server / SECRET_KEY
copy .env.examples .env            # Linux/macOS: cp .env.examples .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Cấu hình tối thiểu trong `.env` để kết nối MS SQL Server:

```env
DEBUG=True
SECRET_KEY=your-strong-secret-key
MSSQL_DRIVER=ODBC Driver 18 for SQL Server
MSSQL_SERVER=localhost
MSSQL_DATABASE=RestaurantChainDB
MSSQL_TRUSTED_CONNECTION=True
MSSQL_TRUST_CERT=yes
```

Khởi tạo cơ sở dữ liệu:

```powershell
# 5. Migrate Django ORM (Multi-tenant SaaS)
.venv\Scripts\python.exe manage.py migrate

# 6. Khởi tạo RestaurantChainDB trên MS SQL Server (24 bảng, Triggers, Procedures, Functions)
.venv\Scripts\python.exe scripts/init_btl2_db.py

# 7. (Tuỳ chọn) Đồng bộ dữ liệu mẫu từ MS SQL Server vào Tenant "membau"
.venv\Scripts\python.exe manage.py sync_from_mssql
```

---

### ⚡️ Quickstart

> 🌐 **Bản chạy thực tế:** **[https://membau.site](https://membau.site)**

Khởi chạy server cục bộ (hỗ trợ cả Tenant Admin, QR Ordering và cổng MS SQL Server trực tiếp):

```powershell
.venv\Scripts\python.exe manage.py runserver
```

Truy cập nhanh các cổng giao diện:
* **Đăng nhập hệ thống:** `http://127.0.0.1:8000/login/`
* **Super Admin (Quản lý các cửa hàng):** `http://127.0.0.1:8000/platform-admin/`
* **Tenant Admin (Quản lý cửa hàng):** `http://127.0.0.1:8000/tenant-admin/`
* **MS SQL Server Portal (24 bảng trực tiếp):** `http://127.0.0.1:8000/sql/`
* **Trang QR Khách hàng (SQL Server):** `http://127.0.0.1:8000/sql/qr/?qrcode=QR-CN1-B01`

---

### 🤖 Architecture

```mermaid
flowchart LR
    U["📱 Khách hàng (QR UI)\n&amp; 💻 Quản lý / Nhân viên"] --> W["Django 5 + Daphne (ASGI)\nMiddleware · RBAC · Channels WS"]
    W -->|"Multi-tenant SaaS\n(Django ORM)"| DB1[("SQLite / PostgreSQL\nTenant · Order · Loyalty")]
    W -->|"Direct pyodbc\n(apps/sqlserver)"| DB2[("MS SQL Server\nRestaurantChainDB\n24 Bảng · Triggers · SP · Func")]
    DB2 -->|"THROW 50001\n&amp; Green Terminal Log"| W
```

---

### ✨ Features

* **QR Customer Ordering (Clean Light Emerald UI)** — Giao diện gọi món di động tối ưu cảm ứng ($\ge 44\text{px}$), tìm kiếm không dấu thời gian thực, món Best Seller, Bottom Sheet chọn tùy chọn/biến thể (`ProductOption` / `ProductVariant`) và theo dõi trạng thái thanh toán realtime.
* **Tách bạch Hoàn tất món &amp; Thanh toán + Sửa hóa đơn** — Đổi trạng thái món sang `COMPLETED` không tự đánh dấu đã trả tiền; chỉ khi nhân viên xác nhận thanh toán mới chốt `is_paid=True` và cộng điểm thành viên. Nhân viên có thể thêm/bớt/sửa số lượng món ngay trên hóa đơn của bàn.
* **Thực đơn linh hoạt** — Hỗ trợ bật/tắt nhanh trạng thái **Còn món / Hết món** (tự động khóa đặt món hết hàng ở trang QR), kéo-thả sắp xếp thứ tự danh mục và món ăn, modal xác nhận xóa an toàn.
* **Khuyến mãi &amp; Hạng thành viên (`Promotion` · `PromotionRank`)** — Áp dụng mã giảm giá theo chi nhánh và hạng khách hàng (`Thành viên`, `Bạc`, `Vàng`, `Kim Cương`, `Đen`), tự động cộng điểm thưởng khi thanh toán.
* **Quản trị Chi nhánh, Nhân sự &amp; Ca làm việc** — Phân quyền `SUPER_ADMIN`, `TENANT_OWNER`, `BRANCH_MANAGER`, `STAFF`, `KITCHEN_STAFF`, `CASHIER`; kiểm soát chặt ràng buộc người giám sát cùng chi nhánh (**R1**), phân công bàn cùng chi nhánh (**R2**) và xếp ca cùng chi nhánh (**R6**).
* **Trang theo dõi &amp; quản lý Khách hàng** — Tra cứu thành viên theo SĐT/tên/hạng, xem số đơn đã thanh toán, tổng chi tiêu và điều chỉnh điểm tích lũy ở cả `/tenant-admin/customers/` và `/sql/customers/`.
* **MS SQL Server Direct Portal (`/sql/`)** — Kết nối trực tiếp `RestaurantChainDB` qua `pyodbc` không qua ORM:
  * **Màn hình 3.1 (`/sql/menu/`)**: CRUD món ăn qua `sp_Product_Insert`, `sp_Product_Update`, `sp_Product_Delete`, hiển thị nguyên văn lỗi `THROW 50001`.
  * **Màn hình 3.2 (`/sql/menu/search/`)**: Tìm kiếm nâng cao đa tiêu chí qua `sp_Product_Search` kèm **Xuất CSV (UTF-8 BOM)** và **Xuất Excel (`.xlsx`)**.
  * **Màn hình 3.3 (`/sql/`)**: Dashboard doanh thu `sp_Dashboard_RevenueByBranch` (Chart.js), danh sách khách sắp lên hạng `fn_CustomersNearNextRank` và tra cứu giảm giá `fn_CalcOrderDiscount`.
* **Green SQL Terminal Logging** — Tự động in mọi câu lệnh SQL (`[SQL PROC]`, `[SQL FUNC]`, `[SQL DML + TRIGGER]`, `[ORM SQL]`) màu xanh lá cây ra terminal khi chạy `DEBUG=True`.

---

### 📊 Database &amp; Verification

| Thành phần `RestaurantChainDB` | Chi tiết triển khai |
| :--- | :--- |
| **24 Bảng chuẩn EERD** | `[RANK]`, `USERS`, `BRANCH`, `EMPLOYEE`, `EMPLOYEE_LANGUAGE`, `CUSTOMER`, `DINING_TABLE`, `EMPLOYEE_TABLE`, `SHIFT`, `EMPLOYEE_SHIFT`, `CATEGORY`, `PRODUCT`, `CATEGORY_PRODUCT`, `BRANCH_PRODUCT`, `PRODUCT_OPTION`, `PRODUCT_APPLIED_OPTION`, `PRODUCT_VARIANT`, `PROMOTION`, `PROMOTION_BRANCH`, `PROMOTION_RANK`, `DINING_SESSION`, `ORDERS`, `ORDER_DETAIL`, `ORDER_DETAIL_VARIANT` |
| **8 Triggers + Filtered Index** | `R1` (`trg_Employee_CheckSupervisor`), `R2` (`trg_EmployeeTable_CheckBranch`), `R3` (`UX_DINING_SESSION_active_table`), `R4` (`trg_Orders_CheckActiveSession`), `R5` (`trg_OrderDetail_ValidateItem`), `R6` (`trg_EmployeeShift_CheckBranch`), `2.2.1` (`trg_Orders_CheckPromotion`), `2.2.2` (`trg_OrderDetail_TotalAmount`, `trg_Orders_LoyaltyPoints`) |
| **5 Stored Procedures** | `sp_Product_Insert`, `sp_Product_Update`, `sp_Product_Delete`, `sp_Product_Search`, `sp_Dashboard_RevenueByBranch` |
| **2 Cursor Functions** | `fn_CalcOrderDiscount(@order_id)`, `fn_CustomersNearNextRank(@max_points_needed)` |

Kiểm thử tự động xác nhận toàn bộ luồng nghiệp vụ và kết nối SQL Server:

```powershell
.venv\Scripts\python.exe manage.py test apps/sqlserver apps/accounts apps/core --verbosity=2
# -> Ran 27 tests — OK
```

---

### 🔗 Key Endpoints

| Đường dẫn | Chức năng |
| :--- | :--- |
| `/login/` | Đăng nhập hệ thống (tự điều hướng theo vai trò) |
| `/platform-admin/` | Dashboard Super Admin quản lý toàn bộ cửa hàng (`Tenant`) |
| `/tenant-admin/` | Dashboard quản lý cửa hàng, bàn ăn, chi nhánh, nhân sự, ca làm, khách hàng |
| `/qr/` | Giao diện gọi món QR của khách hàng (Multi-tenant) |
| `/sql/` | Dashboard Doanh thu &amp; Khách hàng sắp lên hạng (MS SQL Server) |
| `/sql/menu/` | Quản lý Món ăn CRUD qua Stored Procedures |
| `/sql/menu/search/` | Tìm kiếm món ăn nâng cao &amp; Xuất CSV / Excel |
| `/sql/tables/` · `/sql/orders/` | Quản lý Bàn, Phiên ăn (R3) &amp; Thanh toán cộng điểm (2.2.2) |
| `/sql/staff/` · `/sql/shifts/` | Quản lý Nhân sự (R1, R2) &amp; Ca làm việc (R6) |
| `/sql/customers/` | Theo dõi &amp; quản lý Khách hàng thành viên trên SQL Server |
| `/sql/qr/?qrcode=QR-CN1-B01` | Trang QR Khách hàng kết nối trực tiếp `RestaurantChainDB` |
| `/api/docs/` | Tài liệu Swagger / OpenAPI cho REST API `/api/v1/` |

---

### 📁 Project Structure

```text
.
├── apps/
│   ├── accounts/          # User model (SĐT + RBAC), CustomerMembership & LoyaltyService
│   ├── branches/          # Restaurant, Branch, Table, QRCode, Employee, WorkShift, ShiftRecord
│   ├── catalog/           # Category, Product, ProductOption, ProductVariant
│   ├── core/              # Views quản trị, QR ordering, GreenSQLLoggerMiddleware
│   ├── inventory/         # Quản lý tồn kho
│   ├── orders/            # Cart, Order, OrderItem, TableCall & Signals
│   ├── promotions/        # Promotion, PromotionRank, Coupon & PromotionService
│   ├── realtime/          # WebSocket consumers (Django Channels)
│   ├── sqlserver/         # Kết nối pyodbc, Services, Views, URLs & sync_from_mssql
│   └── tenants/           # Tenant model & TenantMiddleware
├── config/                # settings.py, urls.py, asgi.py, wsgi.py
├── docs/                  # Tài liệu kỹ thuật, ghi chú SQL/Triggers & kế hoạch chuyển đổi
├── scripts/               # init_btl2_db.py khởi tạo RestaurantChainDB
├── sql/                   # 01–05 scripts tạo 24 bảng, dữ liệu mẫu, triggers, SP, functions
├── templates/             # Giao diện Django (admin/, customer/, platform/, sqlserver/)
├── static/                # Tài nguyên tĩnh
├── .env.examples          # Mẫu biến môi trường Django & MS SQL Server
├── manage.py
└── requirements.txt
```

---

### 📄 License

Dự án phát triển nền tảng đặt món QR Code **MemBau** &amp; tích hợp hệ quản trị cơ sở dữ liệu **MS SQL Server (`RestaurantChainDB`)** phục vụ triển khai thực tế và học thuật.
#   q r - r e s t a u r a n t - o r d e r i n g - m s s q l  
 