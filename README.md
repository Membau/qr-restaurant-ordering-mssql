<div align="center">
<h1>🍽️ MemBau — QR Ordering SaaS &amp; RestaurantChainDB</h1>
<p>
  <strong>Nền tảng đặt món qua QR Code đa cửa hàng (Multi-tenant) &amp; Quản trị Chuỗi Nhà Hàng</strong><br/>
  Kết hợp <strong>Django 5.x + Channels (WebSocket)</strong> · <strong>MS SQL Server (23 Bảng · Triggers · Stored Procedures · Functions)</strong> · <strong>Tailwind CSS + Chart.js</strong>
</p>
<p>
  <img src="https://img.shields.io/badge/Status-Local%20Dev%20(Pending%20Hosting)-F59E0B?style=flat-square" alt="Pending Hosting" />
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.10+" />
  <img src="https://img.shields.io/badge/Web-Django%205.x-092E20?style=flat-square&logo=django&logoColor=white" alt="Django 5.x" />
  <img src="https://img.shields.io/badge/Database-MS%20SQL%20Server-CC2927?style=flat-square&logo=microsoftsqlserver&logoColor=white" alt="MS SQL Server" />
  <img src="https://img.shields.io/badge/Driver-pyodbc%20%2B%20ODBC%2018-0078D4?style=flat-square" alt="pyodbc + ODBC 18" />
  <img src="https://img.shields.io/badge/Realtime-Django%20Channels-0C4B33?style=flat-square" alt="Django Channels" />
  <img src="https://img.shields.io/badge/UI-Tailwind%20%2B%20Chart.js-06B6D4?style=flat-square&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
</p>
<p>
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

**MemBau** là hệ thống đặt món qua mã QR tại bàn và quản trị vận hành chuỗi nhà hàng theo kiến trúc **Multi-tenant SaaS** kết hợp tầng dữ liệu chuẩn **MS SQL Server (`RestaurantChainDB`)**. Khách hàng quét QR để chọn món, tùy chỉnh biến thể, áp dụng khuyến mãi và tích điểm thành viên trực tiếp trên trình duyệt; nhân viên và quản lý theo dõi đơn hàng, bàn ăn, phân ca, tồn kho và thống kê doanh thu theo thời gian thực.

> [!NOTE]
> **Trạng thái triển khai:** Hiện phiên bản này **chưa được up lên `membau.site`** vì các vấn đề về tương thích hosting (môi trường host hiện tại chưa hỗ trợ chạy MS SQL Server & `ODBC Driver 18 for SQL Server`). Vui lòng cài đặt và chạy trực tiếp ở môi trường local theo hướng dẫn bên dưới.

---

### ⚙️ Installation

Yêu cầu **Python 3.10+**, **MS SQL Server** (đang chạy local) và **ODBC Driver 18 for SQL Server**.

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

# 6. Khởi tạo RestaurantChainDB trên MS SQL Server (23 bảng, Triggers, Procedures, Functions)
.venv\Scripts\python.exe scripts/init_btl2_db.py

# 7. (Tuỳ chọn) Đồng bộ dữ liệu mẫu từ MS SQL Server vào Tenant "membau"
.venv\Scripts\python.exe manage.py sync_from_mssql
```

---

### ⚡️ Quickstart

#### Cách 1: Chạy nhanh bằng file `.bat` (Windows — khuyên dùng)

| Script | Chức năng |
| :--- | :--- |
| `start_mssql.bat` | Kiểm tra/tự bật Windows Service `MSSQLSERVER` (tự xin UAC nếu cần) và kiểm tra kết nối tới `RestaurantChainDB` (hỗ trợ cờ `--no-pause`). |
| `start_web.bat` | Khởi chạy Django/Daphne Web Server tại cổng `8000` (hoặc truyền cổng tùy chọn: `start_web.bat 8080`) với log UTF-8 flush tức thì. |
| `start_all.bat` | Chạy tuần tự `start_mssql.bat --no-pause` rồi tự động khởi động `start_web.bat`. |

```powershell
# Nháy đúp start_all.bat hoặc chạy trong terminal:
.\start_all.bat
```

#### Cách 2: Chạy thủ công bằng Python

```powershell
.venv\Scripts\python.exe manage.py runserver
```

Truy cập nhanh các cổng giao diện:

* **Đăng nhập hệ thống:** `http://127.0.0.1:8000/login/`
* **Super Admin (Quản lý các cửa hàng):** `http://127.0.0.1:8000/platform-admin/`
* **Tenant Admin (Quản lý cửa hàng):** `http://127.0.0.1:8000/tenant-admin/`
* **MS SQL Server Portal (23 bảng trực tiếp):** `http://127.0.0.1:8000/sql/`
* **Trang QR Khách hàng (SQL Server):** `http://127.0.0.1:8000/sql/qr/?qrcode=QR-CN1-B01`

---

### 🤖 Architecture

```mermaid
flowchart LR
    U["Khách hàng (QR UI) & Quản lý / Nhân viên"] --> W["Django 5 + Daphne (ASGI)\nMiddleware · RBAC · Channels WS"]
    W -->|"Multi-tenant SaaS (Django ORM)"| DB1[("SQLite / PostgreSQL\nTenant · Order · Loyalty")]
    W -->|"Direct pyodbc (apps/sqlserver)"| DB2[("MS SQL Server\nRestaurantChainDB\n23 Bảng · Triggers · SP · Func")]
    DB2 -->|"THROW 50001 & Green Terminal Log"| W
```

---

### ✨ Features

* **QR Customer Ordering (Clean Light Emerald UI)** — Giao diện gọi món di động tối ưu cảm ứng (vùng chạm từ 44px trở lên), tìm kiếm không dấu thời gian thực, món Best Seller, Bottom Sheet chọn tùy chọn/biến thể (`ProductOption` / `ProductVariant`) và theo dõi trạng thái thanh toán realtime.
* **Tách bạch Hoàn tất món & Thanh toán + Sửa hóa đơn** — Đổi trạng thái món sang `COMPLETED` không tự đánh dấu đã trả tiền; chỉ khi nhân viên xác nhận thanh toán mới chốt `is_paid=True` và cộng điểm thành viên. Nhân viên có thể thêm/bớt/sửa số lượng món ngay trên hóa đơn của bàn.
* **Thực đơn linh hoạt** — Hỗ trợ bật/tắt nhanh trạng thái **Còn món / Hết món** (tự động khóa đặt món hết hàng ở trang QR), kéo-thả sắp xếp thứ tự danh mục và món ăn, modal xác nhận xóa an toàn.
* **Khuyến mãi & Hạng thành viên (`Promotion` · `PromotionRank`)** — Áp dụng mã giảm giá theo chi nhánh và hạng khách hàng (`Thành viên`, `Bạc`, `Vàng`, `Kim Cương`, `Đen`), tự động cộng điểm thưởng khi thanh toán.
* **Quản trị Chi nhánh, Nhân sự & Ca làm việc** — Phân quyền `SUPER_ADMIN`, `TENANT_OWNER`, `BRANCH_MANAGER`, `STAFF`, `KITCHEN_STAFF`, `CASHIER`; kiểm soát chặt ràng buộc người giám sát cùng chi nhánh (**R1**), phân công bàn cùng chi nhánh (**R2**) và xếp ca cùng chi nhánh (**R6**).
* **Trang theo dõi & quản lý Khách hàng** — Tra cứu thành viên theo SĐT/tên/hạng, xem số đơn đã thanh toán, tổng chi tiêu và điều chỉnh điểm tích lũy ở cả `/tenant-admin/customers/` và `/sql/customers/`.
* **MS SQL Server Direct Portal (`/sql/`)** — Kết nối trực tiếp `RestaurantChainDB` (schema 23 bảng chuẩn hóa: đã bỏ `EMPLOYEE_LANGUAGE`, bỏ `CATEGORY.parent_id`, bổ sung `USERS.password`) qua `pyodbc`:
  * **Màn hình 3.1 (`/sql/menu/`)**: CRUD món ăn qua `sp_Product_Insert`, `sp_Product_Update`, `sp_Product_Delete`, hiển thị nguyên văn lỗi `THROW 50001`.
  * **Màn hình 3.2 (`/sql/menu/search/`)**: Tìm kiếm nâng cao đa tiêu chí qua `sp_Product_Search` kèm **Xuất CSV (UTF-8 BOM)** và **Xuất Excel (`.xlsx`)**.
  * **Màn hình 3.3 (`/sql/`)**: Dashboard doanh thu `sp_Dashboard_RevenueByBranch` (Chart.js), danh sách khách sắp lên hạng `fn_CustomersNearNextRank` và tra cứu giảm giá `fn_CalcOrderDiscount`.
* **Green SQL Terminal Logging** — Tự động bật Windows ANSI VT processing và in mọi câu lệnh SQL (`[SQL PROC]`, `[SQL FUNC]`, `[SQL DML + TRIGGER (...)]`, `[SQL TRIGGER/PROC MSG]`, `[ORM SQL]`) màu xanh lá cây ra terminal khi chạy qua `start_all.bat` hoặc `manage.py runserver`.
* **Tài liệu giải thích từng dòng SQL** — Toàn bộ 9 file (1.662 dòng SQL) được giải thích chi tiết từng dòng tại [`docs/SQL_LINE_BY_LINE_GUIDE.html`](docs/SQL_LINE_BY_LINE_GUIDE.html).

---

### 📊 Database & Verification

| Thành phần `RestaurantChainDB` | Chi tiết triển khai |
| :--- | :--- |
| **23 Bảng chuẩn EERD** | `[RANK]`, `USERS` *(có `password`)*, `BRANCH`, `EMPLOYEE`, `CUSTOMER`, `DINING_TABLE`, `EMPLOYEE_TABLE`, `SHIFT`, `EMPLOYEE_SHIFT`, `CATEGORY`, `PRODUCT`, `CATEGORY_PRODUCT`, `BRANCH_PRODUCT`, `PRODUCT_OPTION`, `PRODUCT_APPLIED_OPTION`, `PRODUCT_VARIANT`, `PROMOTION`, `PROMOTION_BRANCH`, `PROMOTION_RANK`, `DINING_SESSION`, `ORDERS`, `ORDER_DETAIL`, `ORDER_DETAIL_VARIANT` |
| **8 Triggers + Filtered Index** | `R1` (`trg_Employee_CheckSupervisor`), `R2` (`trg_EmployeeTable_CheckBranch`), `R3` (`UX_DINING_SESSION_active_table`), `R4` (`trg_Orders_CheckActiveSession`), `R5` (`trg_OrderDetail_ValidateItem`), `R6` (`trg_EmployeeShift_CheckBranch`), `2.2.1` (`trg_Orders_CheckPromotion`), `2.2.2` (`trg_OrderDetail_TotalAmount`, `trg_Orders_LoyaltyPoints`) |
| **5 Stored Procedures** | `sp_Product_Insert`, `sp_Product_Update`, `sp_Product_Delete`, `sp_Product_Search`, `sp_Dashboard_RevenueByBranch` |
| **2 Cursor Functions** | `fn_CalcOrderDiscount(@order_id)`, `fn_CustomersNearNextRank(@max_points_needed)` |

Kiểm thử tự động xác nhận toàn bộ 15 lệnh SQL (Procedures, Functions, Triggers), luồng log xanh lá và các nghiệp vụ Django:

```powershell
.venv\Scripts\python.exe manage.py test apps/sqlserver apps/accounts apps/core --verbosity=2
# -> Ran 29 tests — OK
```

---

### 🔗 Key Endpoints

| Đường dẫn | Chức năng |
| :--- | :--- |
| `/login/` | Đăng nhập hệ thống (tự điều hướng theo vai trò) |
| `/platform-admin/` | Dashboard Super Admin quản lý toàn bộ cửa hàng (`Tenant`) |
| `/tenant-admin/` | Dashboard quản lý cửa hàng, bàn ăn, chi nhánh, nhân sự, ca làm, khách hàng |
| `/qr/` | Giao diện gọi món QR của khách hàng (Multi-tenant) |
| `/sql/` | Dashboard Doanh thu & Khách hàng sắp lên hạng (MS SQL Server) |
| `/sql/menu/` | Quản lý Món ăn CRUD qua Stored Procedures |
| `/sql/menu/search/` | Tìm kiếm món ăn nâng cao & Xuất CSV / Excel |
| `/sql/tables/` · `/sql/orders/` | Quản lý Bàn, Phiên ăn (R3) & Thanh toán cộng điểm (2.2.2) |
| `/sql/staff/` · `/sql/shifts/` | Quản lý Nhân sự (R1, R2) & Ca làm việc (R6) |
| `/sql/customers/` | Theo dõi & quản lý Khách hàng thành viên trên SQL Server |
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
│   ├── sqlserver/         # Kết nối pyodbc, Services, Views, URLs, Tests & sync_from_mssql
│   └── tenants/           # Tenant model & TenantMiddleware
├── config/                # settings.py, urls.py, asgi.py, wsgi.py
├── docs/
│   ├── SQL_LINE_BY_LINE_GUIDE.html        # Giải thích chi tiết từng dòng của 9 file SQL (1.652 dòng) + tab Đặc tả BTL2
│   ├── BTL2_CHANGES_AND_SQL_REFERENCE.html # Tổng hợp thay đổi & bản đồ đối tượng SQL
│   ├── SQL_AND_TRIGGERS_NOTES.md          # Ghi chú schema & các trigger nghiệp vụ
│   └── ...                                # Các tài liệu triển khai & thiết kế khác
├── scripts/               # init_btl2_db.py khởi tạo RestaurantChainDB
├── sql/                   # 01–05 scripts tạo 23 bảng, dữ liệu mẫu, triggers, SP, functions
│   └── tests/             # 5 kịch bản test SSMS (test_Bin, test_functions_Long, test_procedures_Tai, test_triggers_Long, test_triggers_procedures_Gia_Thuan)
├── update/                # Nguồn script SQL cập nhật & kiểm thử từ nhóm BTL2
├── templates/             # Giao diện Django (admin/, customer/, platform/, sqlserver/)
├── static/                # Tài nguyên tĩnh
├── start_mssql.bat        # Kiểm tra & khởi động dịch vụ MS SQL Server
├── start_web.bat          # Khởi động Django Web Server (flush log UTF-8)
├── start_all.bat          # Khởi động cả MS SQL Server lẫn Web Server
├── .env.examples          # Mẫu biến môi trường Django & MS SQL Server
├── manage.py
└── requirements.txt
```

---

### 📄 License

Dự án phát triển nền tảng đặt món QR Code **MemBau** & tích hợp hệ quản trị cơ sở dữ liệu **MS SQL Server (`RestaurantChainDB`)** phục vụ triển khai thực tế và học thuật.
