/* =====================================================================
   BTL2 - Nhóm 8 - Hệ thống quản lý chuỗi nhà hàng
   File 01: TẠO CSDL VÀ 24 BẢNG (người viết: A)
   Thứ tự chạy: 01 (bảng) -> 03 (dữ liệu) -> 02 (trigger) -> 04, 05.
   Chạy lại file này sẽ xóa sạch bảng, dữ liệu và trigger -> chạy lại 03, 02.
   Trong DBeaver: bấm Option+X (Execute SQL Script).
   ===================================================================== */

IF DB_ID('RestaurantChainDB') IS NULL
    CREATE DATABASE RestaurantChainDB;
GO
USE RestaurantChainDB;
GO

-- Xóa bảng cũ (nếu có): gỡ khóa ngoại vòng BRANCH <-> EMPLOYEE trước, rồi xóa bảng con trước bảng cha
IF OBJECT_ID('BRANCH') IS NOT NULL
    ALTER TABLE BRANCH DROP CONSTRAINT FK_BRANCH_MANAGER;

DROP TABLE IF EXISTS
    ORDER_DETAIL_VARIANT, ORDER_DETAIL, ORDERS, DINING_SESSION,
    PROMOTION_RANK, PROMOTION_BRANCH, PROMOTION,
    PRODUCT_VARIANT, PRODUCT_APPLIED_OPTION, PRODUCT_OPTION,
    BRANCH_PRODUCT, CATEGORY_PRODUCT, PRODUCT, CATEGORY,
    EMPLOYEE_SHIFT, SHIFT, EMPLOYEE_TABLE, DINING_TABLE,
    CUSTOMER, EMPLOYEE_LANGUAGE, EMPLOYEE, BRANCH, USERS, [RANK];
GO

/* ===================== 1. NGƯỜI DÙNG - HẠNG THÀNH VIÊN ===================== */
CREATE TABLE [RANK] (
    rank_id     INT IDENTITY(1,1) CONSTRAINT PK_RANK PRIMARY KEY,
    name        NVARCHAR(50) NOT NULL CONSTRAINT UQ_RANK_name UNIQUE,
    min_points  INT          NOT NULL CONSTRAINT UQ_RANK_min_points UNIQUE
                CONSTRAINT CK_RANK_min_points CHECK (min_points >= 0)
);

CREATE TABLE USERS (
    user_id     INT IDENTITY(1,1) CONSTRAINT PK_USERS PRIMARY KEY,
    first_name  NVARCHAR(50)  NOT NULL,              -- tên
    last_name   NVARCHAR(50)  NOT NULL,              -- họ và tên đệm
    phone       VARCHAR(11)   NOT NULL CONSTRAINT UQ_USERS_phone UNIQUE,
    email       VARCHAR(100)  NOT NULL CONSTRAINT UQ_USERS_email UNIQUE,
    -- SĐT: 10-11 ký tự, bắt đầu bằng 0, chỉ gồm chữ số
    CONSTRAINT CK_USERS_phone CHECK (LEN(phone) BETWEEN 10 AND 11
                                     AND phone LIKE '0%' AND phone NOT LIKE '%[^0-9]%'),
    -- Email: dạng ten@domain.xx, không có khoảng trắng
    CONSTRAINT CK_USERS_email CHECK (email LIKE '%_@_%._%' AND email NOT LIKE '% %')
);

/* ===================== 2. CHI NHÁNH - NHÂN VIÊN - KHÁCH HÀNG ===================== */
CREATE TABLE BRANCH (
    branch_id        INT IDENTITY(1,1) CONSTRAINT PK_BRANCH PRIMARY KEY,
    name             NVARCHAR(100) NOT NULL CONSTRAINT UQ_BRANCH_name UNIQUE,
    building_number  NVARCHAR(20)  NOT NULL,
    street           NVARCHAR(100) NOT NULL,
    city             NVARCHAR(50)  NOT NULL,
    manager_id       INT NULL       -- khóa ngoại thêm sau khi có bảng EMPLOYEE (khóa ngoại vòng)
);

CREATE TABLE EMPLOYEE (
    user_id        INT NOT NULL CONSTRAINT PK_EMPLOYEE PRIMARY KEY,
    role           VARCHAR(10) NOT NULL
                   CONSTRAINT CK_EMPLOYEE_role CHECK (role IN ('Manager', 'Staff', 'Cashier', 'Chef')),
    status         VARCHAR(10) NOT NULL CONSTRAINT DF_EMPLOYEE_status DEFAULT 'Active'
                   CONSTRAINT CK_EMPLOYEE_status CHECK (status IN ('Active', 'Inactive')),
    branch_id      INT NOT NULL,     -- mỗi nhân viên làm việc tại đúng 1 chi nhánh
    supervisor_id  INT NULL,
    CONSTRAINT FK_EMPLOYEE_USERS      FOREIGN KEY (user_id)       REFERENCES USERS(user_id),
    CONSTRAINT FK_EMPLOYEE_BRANCH     FOREIGN KEY (branch_id)     REFERENCES BRANCH(branch_id),
    CONSTRAINT FK_EMPLOYEE_SUPERVISOR FOREIGN KEY (supervisor_id) REFERENCES EMPLOYEE(user_id),
    CONSTRAINT CK_EMPLOYEE_not_self_supervise CHECK (supervisor_id <> user_id)
);

-- Khóa ngoại vòng BRANCH.manager_id -> EMPLOYEE
ALTER TABLE BRANCH ADD CONSTRAINT FK_BRANCH_MANAGER
    FOREIGN KEY (manager_id) REFERENCES EMPLOYEE(user_id);

CREATE TABLE EMPLOYEE_LANGUAGE (            -- thuộc tính đa trị language
    user_id   INT NOT NULL,
    language  NVARCHAR(30) NOT NULL,
    CONSTRAINT PK_EMPLOYEE_LANGUAGE PRIMARY KEY (user_id, language),
    CONSTRAINT FK_EMPLOYEE_LANGUAGE_EMPLOYEE FOREIGN KEY (user_id)
        REFERENCES EMPLOYEE(user_id) ON DELETE CASCADE
);

CREATE TABLE CUSTOMER (
    user_id         INT NOT NULL CONSTRAINT PK_CUSTOMER PRIMARY KEY,
    loyalty_points  INT NOT NULL CONSTRAINT DF_CUSTOMER_points DEFAULT 0
                    CONSTRAINT CK_CUSTOMER_points CHECK (loyalty_points >= 0),  -- dẫn xuất, trigger 2.2.2 tính
    rank_id         INT NOT NULL,
    CONSTRAINT FK_CUSTOMER_USERS FOREIGN KEY (user_id) REFERENCES USERS(user_id),
    CONSTRAINT FK_CUSTOMER_RANK  FOREIGN KEY (rank_id) REFERENCES [RANK](rank_id)
);

/* ===================== 3. BÀN ĂN - PHÂN CÔNG - CA LÀM ===================== */
CREATE TABLE DINING_TABLE (
    table_id   INT IDENTITY(1,1) CONSTRAINT PK_DINING_TABLE PRIMARY KEY,
    name       NVARCHAR(20) NOT NULL,
    status     VARCHAR(15)  NOT NULL CONSTRAINT DF_DINING_TABLE_status DEFAULT 'Available'
               CONSTRAINT CK_DINING_TABLE_status CHECK (status IN ('Available', 'Occupied', 'Reserved', 'Maintenance')),
    qrcode     VARCHAR(100) NOT NULL CONSTRAINT UQ_DINING_TABLE_qrcode UNIQUE,
    branch_id  INT NOT NULL,
    CONSTRAINT FK_DINING_TABLE_BRANCH FOREIGN KEY (branch_id) REFERENCES BRANCH(branch_id),
    CONSTRAINT UQ_DINING_TABLE_branch_name UNIQUE (branch_id, name)   -- tên bàn không trùng trong 1 chi nhánh
);

CREATE TABLE EMPLOYEE_TABLE (               -- mối liên kết N:M "Phục vụ"
    user_id   INT NOT NULL,
    table_id  INT NOT NULL,
    CONSTRAINT PK_EMPLOYEE_TABLE PRIMARY KEY (user_id, table_id),
    CONSTRAINT FK_EMPLOYEE_TABLE_EMPLOYEE FOREIGN KEY (user_id)  REFERENCES EMPLOYEE(user_id),
    CONSTRAINT FK_EMPLOYEE_TABLE_TABLE    FOREIGN KEY (table_id) REFERENCES DINING_TABLE(table_id)
);

CREATE TABLE SHIFT (
    shift_id    INT IDENTITY(1,1) CONSTRAINT PK_SHIFT PRIMARY KEY,
    work_date   DATE NOT NULL,
    start_time  TIME NOT NULL,
    end_time    TIME NOT NULL,
    branch_id   INT  NOT NULL,
    CONSTRAINT FK_SHIFT_BRANCH FOREIGN KEY (branch_id) REFERENCES BRANCH(branch_id),
    CONSTRAINT CK_SHIFT_time CHECK (start_time < end_time),
    CONSTRAINT UQ_SHIFT UNIQUE (branch_id, work_date, start_time)
);

CREATE TABLE EMPLOYEE_SHIFT (               -- mối liên kết N:M "Làm ca"
    user_id   INT NOT NULL,
    shift_id  INT NOT NULL,
    CONSTRAINT PK_EMPLOYEE_SHIFT PRIMARY KEY (user_id, shift_id),
    CONSTRAINT FK_EMPLOYEE_SHIFT_EMPLOYEE FOREIGN KEY (user_id)  REFERENCES EMPLOYEE(user_id),
    CONSTRAINT FK_EMPLOYEE_SHIFT_SHIFT    FOREIGN KEY (shift_id) REFERENCES SHIFT(shift_id) ON DELETE CASCADE
);

/* ===================== 4. DANH MỤC - SẢN PHẨM - TÙY CHỌN ===================== */
CREATE TABLE CATEGORY (
    category_id   INT IDENTITY(1,1) CONSTRAINT PK_CATEGORY PRIMARY KEY,
    name          NVARCHAR(100) NOT NULL CONSTRAINT UQ_CATEGORY_name UNIQUE,
    is_available  BIT NOT NULL CONSTRAINT DF_CATEGORY_is_available DEFAULT 1,
    parent_id     INT NULL,
    CONSTRAINT FK_CATEGORY_PARENT FOREIGN KEY (parent_id) REFERENCES CATEGORY(category_id),
    CONSTRAINT CK_CATEGORY_parent CHECK (parent_id <> category_id)
);

CREATE TABLE PRODUCT (
    product_id  INT IDENTITY(1,1) CONSTRAINT PK_PRODUCT PRIMARY KEY,
    name        NVARCHAR(100)  NOT NULL CONSTRAINT UQ_PRODUCT_name UNIQUE,
    base_price  DECIMAL(12,0)  NOT NULL CONSTRAINT CK_PRODUCT_base_price CHECK (base_price > 0),
    image       VARCHAR(255)   NULL,
    is_active   BIT NOT NULL CONSTRAINT DF_PRODUCT_is_active DEFAULT 1    -- 0 = đã ngừng bán (xóa mềm)
);

CREATE TABLE CATEGORY_PRODUCT (             -- mối liên kết N:M "Gồm"
    category_id  INT NOT NULL,
    product_id   INT NOT NULL,
    CONSTRAINT PK_CATEGORY_PRODUCT PRIMARY KEY (category_id, product_id),
    CONSTRAINT FK_CATEGORY_PRODUCT_CATEGORY FOREIGN KEY (category_id) REFERENCES CATEGORY(category_id),
    CONSTRAINT FK_CATEGORY_PRODUCT_PRODUCT  FOREIGN KEY (product_id)  REFERENCES PRODUCT(product_id)
);

CREATE TABLE BRANCH_PRODUCT (               -- mối liên kết N:M "Thuộc", thuộc tính stock_available
    branch_id        INT NOT NULL,
    product_id       INT NOT NULL,
    stock_available  INT NOT NULL CONSTRAINT DF_BRANCH_PRODUCT_stock DEFAULT 0
                     CONSTRAINT CK_BRANCH_PRODUCT_stock CHECK (stock_available >= 0),
    CONSTRAINT PK_BRANCH_PRODUCT PRIMARY KEY (branch_id, product_id),
    CONSTRAINT FK_BRANCH_PRODUCT_BRANCH  FOREIGN KEY (branch_id)  REFERENCES BRANCH(branch_id),
    CONSTRAINT FK_BRANCH_PRODUCT_PRODUCT FOREIGN KEY (product_id) REFERENCES PRODUCT(product_id)
);

CREATE TABLE PRODUCT_OPTION (
    product_option_id  INT IDENTITY(1,1) CONSTRAINT PK_PRODUCT_OPTION PRIMARY KEY,
    name               NVARCHAR(50) NOT NULL CONSTRAINT UQ_PRODUCT_OPTION_name UNIQUE
);

CREATE TABLE PRODUCT_APPLIED_OPTION (       -- mối liên kết N:M "Áp dụng"
    product_id         INT NOT NULL,
    product_option_id  INT NOT NULL,
    CONSTRAINT PK_PRODUCT_APPLIED_OPTION PRIMARY KEY (product_id, product_option_id),
    CONSTRAINT FK_PAO_PRODUCT FOREIGN KEY (product_id)        REFERENCES PRODUCT(product_id),
    CONSTRAINT FK_PAO_OPTION  FOREIGN KEY (product_option_id) REFERENCES PRODUCT_OPTION(product_option_id)
);

CREATE TABLE PRODUCT_VARIANT (              -- thực thể yếu của PRODUCT_OPTION
    product_option_id   INT NOT NULL,
    product_variant_id  INT NOT NULL,       -- khóa riêng phần: 1, 2, 3... trong mỗi tùy chọn
    name                NVARCHAR(50) NOT NULL,
    CONSTRAINT PK_PRODUCT_VARIANT PRIMARY KEY (product_option_id, product_variant_id),
    CONSTRAINT FK_PRODUCT_VARIANT_OPTION FOREIGN KEY (product_option_id)
        REFERENCES PRODUCT_OPTION(product_option_id) ON DELETE CASCADE,
    CONSTRAINT UQ_PRODUCT_VARIANT_name UNIQUE (product_option_id, name)
);

/* ===================== 5. KHUYẾN MÃI ===================== */
CREATE TABLE PROMOTION (
    promotion_id  INT IDENTITY(1,1) CONSTRAINT PK_PROMOTION PRIMARY KEY,
    name          NVARCHAR(100) NOT NULL,
    condition     NVARCHAR(255) NULL,       -- mô tả điều kiện áp dụng
    start_date    DATE NOT NULL,
    end_date      DATE NOT NULL,
    CONSTRAINT CK_PROMOTION_dates CHECK (start_date <= end_date)
);

CREATE TABLE PROMOTION_BRANCH (             -- mối liên kết N:M "Áp dụng tại"
    promotion_id  INT NOT NULL,
    branch_id     INT NOT NULL,
    CONSTRAINT PK_PROMOTION_BRANCH PRIMARY KEY (promotion_id, branch_id),
    CONSTRAINT FK_PROMOTION_BRANCH_PROMOTION FOREIGN KEY (promotion_id) REFERENCES PROMOTION(promotion_id),
    CONSTRAINT FK_PROMOTION_BRANCH_BRANCH    FOREIGN KEY (branch_id)    REFERENCES BRANCH(branch_id)
);

CREATE TABLE PROMOTION_RANK (               -- mối liên kết N:M "Ưu đãi", benefit là thuộc tính phức hợp
    promotion_id      INT NOT NULL,
    rank_id           INT NOT NULL,
    discount_percent  DECIMAL(5,2)  NOT NULL CONSTRAINT DF_PROMOTION_RANK_percent DEFAULT 0
                      CONSTRAINT CK_PROMOTION_RANK_percent CHECK (discount_percent BETWEEN 0 AND 100),
    max_discount      DECIMAL(12,0) NOT NULL CONSTRAINT DF_PROMOTION_RANK_max DEFAULT 0
                      CONSTRAINT CK_PROMOTION_RANK_max CHECK (max_discount >= 0),         -- 0 = không giới hạn
    bonus_points      INT           NOT NULL CONSTRAINT DF_PROMOTION_RANK_bonus DEFAULT 0
                      CONSTRAINT CK_PROMOTION_RANK_bonus CHECK (bonus_points >= 0),
    CONSTRAINT PK_PROMOTION_RANK PRIMARY KEY (promotion_id, rank_id),
    CONSTRAINT FK_PROMOTION_RANK_PROMOTION FOREIGN KEY (promotion_id) REFERENCES PROMOTION(promotion_id),
    CONSTRAINT FK_PROMOTION_RANK_RANK      FOREIGN KEY (rank_id)      REFERENCES [RANK](rank_id),
    CONSTRAINT CK_PROMOTION_RANK_has_benefit CHECK (discount_percent > 0 OR bonus_points > 0)
);

/* ===================== 6. PHIÊN ĂN - ĐƠN HÀNG ===================== */
CREATE TABLE DINING_SESSION (
    session_id   INT IDENTITY(1,1) CONSTRAINT PK_DINING_SESSION PRIMARY KEY,
    status       VARCHAR(15) NOT NULL CONSTRAINT DF_DINING_SESSION_status DEFAULT 'Active'
                 CONSTRAINT CK_DINING_SESSION_status CHECK (status IN ('Active', 'Completed', 'Cancelled')),
    table_id     INT NOT NULL,
    customer_id  INT NULL,                  -- NULL = khách vãng lai
    CONSTRAINT FK_DINING_SESSION_TABLE    FOREIGN KEY (table_id)    REFERENCES DINING_TABLE(table_id),
    CONSTRAINT FK_DINING_SESSION_CUSTOMER FOREIGN KEY (customer_id) REFERENCES CUSTOMER(user_id)
);
-- R3: mỗi bàn có tối đa 1 phiên 'Active' (UNIQUE chỉ xét các dòng có status = 'Active')
CREATE UNIQUE INDEX UX_DINING_SESSION_active_table ON DINING_SESSION(table_id) WHERE status = 'Active';

CREATE TABLE ORDERS (
    order_id      INT IDENTITY(1,1) CONSTRAINT PK_ORDERS PRIMARY KEY,
    status        VARCHAR(10) NOT NULL CONSTRAINT DF_ORDERS_status DEFAULT 'Pending'
                  CONSTRAINT CK_ORDERS_status CHECK (status IN ('Pending', 'Paid', 'Cancelled')),
    created_at    DATETIME NOT NULL CONSTRAINT DF_ORDERS_created_at DEFAULT GETDATE()
                  CONSTRAINT CK_ORDERS_created_at CHECK (created_at <= GETDATE()),
    session_id    INT NOT NULL,
    promotion_id  INT NULL,                 -- NULL = không áp dụng CTKM
    total_amount  DECIMAL(12,0) NOT NULL CONSTRAINT DF_ORDERS_total DEFAULT 0
                  CONSTRAINT CK_ORDERS_total CHECK (total_amount >= 0),               -- dẫn xuất, trigger 2.2.2 tính
    CONSTRAINT FK_ORDERS_SESSION   FOREIGN KEY (session_id)   REFERENCES DINING_SESSION(session_id),
    CONSTRAINT FK_ORDERS_PROMOTION FOREIGN KEY (promotion_id) REFERENCES PROMOTION(promotion_id)
);

CREATE TABLE ORDER_DETAIL (                 -- thực thể yếu của ORDERS
    order_id        INT NOT NULL,
    orderdetail_id  INT NOT NULL,           -- khóa riêng phần: 1, 2, 3... trong mỗi đơn
    quantity        INT NOT NULL CONSTRAINT CK_ORDER_DETAIL_quantity CHECK (quantity >= 1),
    price_at_time   DECIMAL(12,0) NOT NULL CONSTRAINT CK_ORDER_DETAIL_price CHECK (price_at_time > 0),
    product_id      INT NOT NULL,
    subtotal        AS (quantity * price_at_time),   -- thuộc tính dẫn xuất (cột tính toán)
    CONSTRAINT PK_ORDER_DETAIL PRIMARY KEY (order_id, orderdetail_id),
    CONSTRAINT FK_ORDER_DETAIL_ORDERS  FOREIGN KEY (order_id)   REFERENCES ORDERS(order_id) ON DELETE CASCADE,
    CONSTRAINT FK_ORDER_DETAIL_PRODUCT FOREIGN KEY (product_id) REFERENCES PRODUCT(product_id)
);

CREATE TABLE ORDER_DETAIL_VARIANT (         -- mối liên kết N:M "Đã chọn"
    order_id            INT NOT NULL,
    orderdetail_id      INT NOT NULL,
    product_option_id   INT NOT NULL,
    product_variant_id  INT NOT NULL,
    CONSTRAINT PK_ORDER_DETAIL_VARIANT PRIMARY KEY (order_id, orderdetail_id, product_option_id, product_variant_id),
    CONSTRAINT FK_ODV_ORDER_DETAIL FOREIGN KEY (order_id, orderdetail_id)
        REFERENCES ORDER_DETAIL(order_id, orderdetail_id) ON DELETE CASCADE,
    CONSTRAINT FK_ODV_PRODUCT_VARIANT FOREIGN KEY (product_option_id, product_variant_id)
        REFERENCES PRODUCT_VARIANT(product_option_id, product_variant_id)
);
