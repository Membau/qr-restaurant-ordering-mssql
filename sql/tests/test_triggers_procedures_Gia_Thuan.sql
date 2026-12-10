-- HƯỚNG DẪN SỬ DỤNG TRONG SSMS:
-- 1. Chạy trước 4 file nền theo thứ tự:
--      01_create_tables.sql -> BTL2_insert_sample_data_2.sql
--      -> 02_triggers_Le_Gia_Thuan.sql -> 04_procedures.sql
-- 2. Bôi đen (highlight) TỪNG KHỐI QUERY bên dưới và nhấn F5 (Execute).
-- 3. Mỗi khối đều tự đủ dữ liệu, KHÔNG dùng TRY...CATCH để SSMS hiển thị
--    trực tiếp bảng kết quả (ca ĐÚNG) hoặc thông báo lỗi đỏ (ca VI PHẠM).
-- ============================================================================

USE RestaurantChainDB;
GO

-- ============================================================================
-- PHẦN 1: KIỂM THỬ TRIGGER R1 (trg_Employee_CheckSupervisor - Bảng EMPLOYEE)
-- Ràng buộc: Người giám sát phải có role = 'Manager' và làm cùng chi nhánh.
-- ============================================================================

-- [R1 - Test 1 - HỢP LỆ] Gán Manager chi nhánh 1 (user_id = 1) giám sát nhân viên chi nhánh 1 (user_id = 2)
UPDATE dbo.EMPLOYEE
SET supervisor_id = 1
WHERE user_id = 2;

SELECT user_id, role, status, branch_id, supervisor_id
FROM dbo.EMPLOYEE
WHERE user_id IN (1, 2);
GO

-- [R1 - Test 2 - VI PHẠM] Gán người giám sát KHÔNG phải Manager (user_id = 2 có role = 'Staff')
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R1
UPDATE dbo.EMPLOYEE
SET supervisor_id = 2
WHERE user_id = 3;
GO

-- [R1 - Test 3 - VI PHẠM] Gán người giám sát là Manager (user_id = 4, chi nhánh 2) nhưng KHÁC chi nhánh với nhân viên (user_id = 2, chi nhánh 1)
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R1
UPDATE dbo.EMPLOYEE
SET supervisor_id = 4
WHERE user_id = 2;
GO

-- [R1 - Test 4 - VI PHẠM] Chuyển chi nhánh của chính Manager (user_id = 1) sang chi nhánh 2 trong khi đang giám sát nhân viên ở chi nhánh 1
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R1
UPDATE dbo.EMPLOYEE
SET branch_id = 2
WHERE user_id = 1;
GO


-- ============================================================================
-- PHẦN 2: KIỂM THỬ TRIGGER R5 (trg_OrderDetail_ValidateItem - Bảng ORDER_DETAIL)
-- Ràng buộc: Món đang bán (is_active = 1), có danh mục khả dụng (is_available = 1),
--            quantity <= tồn kho tại chi nhánh, price_at_time = base_price.
-- ============================================================================

-- [R5 - Test 1 - HỢP LỆ] Thêm món hợp lệ (product_id = 5: Tôm sú tươi, giá 139.000đ) vào đơn Pending (order_id = 16, chi nhánh 1)
INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (
    16,
    (SELECT ISNULL(MAX(orderdetail_id), 0) + 1 FROM dbo.ORDER_DETAIL WHERE order_id = 16),
    2,
    139000,
    5
);

SELECT * FROM dbo.ORDER_DETAIL WHERE order_id = 16;
GO

-- [R5 - Dọn dữ liệu Test 1] Xóa dòng vừa thêm ở Test 1 để giữ nguyên đơn 16 ban đầu (tùy chọn chạy)
DELETE FROM dbo.ORDER_DETAIL
WHERE order_id = 16 AND product_id = 5;
GO

-- [R5 - Test 2 - VI PHẠM] Sai đơn giá lúc thêm (price_at_time = 999.999đ khác base_price = 139.000đ)
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R5 (price_at_time phải bằng base_price)
INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (
    16,
    (SELECT ISNULL(MAX(orderdetail_id), 0) + 1 FROM dbo.ORDER_DETAIL WHERE order_id = 16),
    1,
    999999,
    5
);
GO

-- [R5 - Test 3 - VI PHẠM] Đặt số lượng vượt quá tồn kho tại chi nhánh 1 (quantity = 99999 > stock_available = 132)
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R5 (vượt quá tồn kho)
INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (
    16,
    (SELECT ISNULL(MAX(orderdetail_id), 0) + 1 FROM dbo.ORDER_DETAIL WHERE order_id = 16),
    99999,
    139000,
    5
);
GO

-- [R5 - Test 4 - VI PHẠM] Thêm món thuộc danh mục tạm ngưng (product_id = 13: Lẩu cua đồng mùa thu, thuộc category_id = 6 có is_available = 0)
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R5 (không thuộc danh mục khả dụng)
INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (
    16,
    (SELECT ISNULL(MAX(orderdetail_id), 0) + 1 FROM dbo.ORDER_DETAIL WHERE order_id = 16),
    1,
    349000,
    13
);
GO

-- [R5 - Test 5 - VI PHẠM] Thêm món đã ngừng bán (is_active = 0)
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R5 (món đã ngừng bán)
UPDATE dbo.PRODUCT SET is_active = 0 WHERE product_id = 11;

INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (
    16,
    (SELECT ISNULL(MAX(orderdetail_id), 0) + 1 FROM dbo.ORDER_DETAIL WHERE order_id = 16),
    1,
    35000,
    11
);
GO


-- ============================================================================
-- PHẦN 3: EXECUTE CÁC STORED PROCEDURE (CÂU 2.1 - BẢNG PRODUCT)
-- ============================================================================

-- ----------------------------------------------------------------------------
-- 3.1. Thủ tục sp_Product_Insert (Thêm món ăn mới)
-- ----------------------------------------------------------------------------

-- [Insert - Test 1 - HỢP LỆ] Thêm món mới hợp lệ vào danh mục 1 (Món chính)
EXEC dbo.sp_Product_Insert
    @name        = N'Cơm chiên hải sản đặc biệt',
    @base_price  = 85000,
    @image       = N'com_chien_hai_san.jpg',
    @category_id = 1;

SELECT * FROM dbo.PRODUCT WHERE name = N'Cơm chiên hải sản đặc biệt';
GO

-- [Insert - Test 2 - VI PHẠM] Tên món rỗng hoặc chỉ chứa khoảng trắng
-- Kỳ vọng: Báo lỗi Msg 50001 - Tên món không được để trống.
EXEC dbo.sp_Product_Insert
    @name        = N'     ',
    @base_price  = 50000,
    @image       = NULL,
    @category_id = 1;
GO

-- [Insert - Test 3 - VI PHẠM] Tên món vượt quá 100 ký tự
-- Kỳ vọng: Báo lỗi Msg 50001 - Tên món không được vượt quá 100 ký tự.
EXEC dbo.sp_Product_Insert
    @name        = N'Món ăn đặc biệt thượng hạng siêu cấp vip pro max phiên bản giới hạn chỉ phục vụ vào cuối tuần tại chuỗi nhà hàng Membau',
    @base_price  = 90000,
    @image       = NULL,
    @category_id = 1;
GO

-- [Insert - Test 4 - VI PHẠM] Trùng tên món đã tồn tại (không phân biệt hoa thường)
-- Kỳ vọng: Báo lỗi Msg 50001 - Món "lẩu thái tomyum" đã tồn tại.
EXEC dbo.sp_Product_Insert
    @name        = N'lẩu thái tomyum',
    @base_price  = 329000,
    @image       = N'lau.jpg',
    @category_id = 2;
GO

-- [Insert - Test 5 - VI PHẠM] Giá bán <= 0 hoặc > 10.000.000đ
-- Kỳ vọng: Báo lỗi Msg 50001 - Giá bán phải lớn hơn 0 và không quá 10.000.000₫.
EXEC dbo.sp_Product_Insert
    @name        = N'Món giá không hợp lệ',
    @base_price  = 15000000,
    @image       = NULL,
    @category_id = 1;
GO

-- [Insert - Test 6 - VI PHẠM] Định dạng ảnh không hợp lệ (không thuộc .jpg, .jpeg, .png, .webp)
-- Kỳ vọng: Báo lỗi Msg 50001 - Định dạng ảnh không hợp lệ.
EXEC dbo.sp_Product_Insert
    @name        = N'Món sai định dạng ảnh',
    @base_price  = 65000,
    @image       = N'mon_moi.gif',
    @category_id = 1;
GO

-- [Insert - Test 7 - VI PHẠM] Danh mục không tồn tại hoặc đang tạm ngưng (category_id = 6 có is_available = 0)
-- Kỳ vọng: Báo lỗi Msg 50001 - Danh mục 6 không tồn tại hoặc đang tạm ngưng.
EXEC dbo.sp_Product_Insert
    @name        = N'Món danh mục tạm ngưng',
    @base_price  = 65000,
    @image       = N'mon_moi.png',
    @category_id = 6;
GO


-- ----------------------------------------------------------------------------
-- 3.2. Thủ tục sp_Product_Update (Cập nhật thông tin món ăn)
-- ----------------------------------------------------------------------------

-- [Update - Test 1 - HỢP LỆ] Sửa thông tin món với mức giá nằm trong biên độ <= 50%
DECLARE @id_update INT = ISNULL(
    (SELECT TOP 1 product_id FROM dbo.PRODUCT WHERE name = N'Cơm chiên hải sản đặc biệt'),
    4
);

EXEC dbo.sp_Product_Update
    @product_id = @id_update,
    @name       = N'Cơm chiên hải sản VIP',
    @base_price = 120000,
    @image      = N'com_chien_vip.webp';
GO

-- [Update - Test 2 - VI PHẠM] Sửa món không tồn tại (@product_id = 99999)
-- Kỳ vọng: Báo lỗi Msg 50001 - Không tìm thấy món có mã 99999.
EXEC dbo.sp_Product_Update
    @product_id = 99999,
    @name       = N'Món không tồn tại',
    @base_price = 50000,
    @image      = NULL;
GO

-- [Update - Test 3 - VI PHẠM] Đổi tên trùng với một món khác đã có (trùng với món 1: Lẩu Thái Tomyum)
-- Kỳ vọng: Báo lỗi Msg 50001 - Món "Lẩu Thái Tomyum" đã tồn tại.
EXEC dbo.sp_Product_Update
    @product_id = 4,
    @name       = N'Lẩu Thái Tomyum',
    @base_price = 159000,
    @image      = N'images/bo-my.jpg';
GO

-- [Update - Test 4 - VI PHẠM] Giá mới chênh lệch quá 50% so với giá hiện tại (món 4 giá 159.000đ -> sửa thành 300.000đ)
-- Kỳ vọng: Báo lỗi Msg 50001 - Giá mới chênh quá 50% so với giá hiện tại.
EXEC dbo.sp_Product_Update
    @product_id = 4,
    @name       = N'Bò Mỹ thái lát',
    @base_price = 300000,
    @image      = N'images/bo-my.jpg';
GO


-- ----------------------------------------------------------------------------
-- 3.3. Thủ tục sp_Product_Delete (Xóa món ăn: Xóa cứng / Xóa mềm / Chặn xóa)
-- ----------------------------------------------------------------------------

-- [Delete - Test 1 - HỢP LỆ - XÓA CỨNG] Xóa món 11 (Kem trà xanh - chưa từng xuất hiện trong bất kỳ hóa đơn nào)
-- Kỳ vọng: Trả về HARD_DELETE, xóa vĩnh viễn khỏi PRODUCT, CATEGORY_PRODUCT, BRANCH_PRODUCT, PRODUCT_APPLIED_OPTION
EXEC dbo.sp_Product_Delete @product_id = 11;

SELECT * FROM dbo.PRODUCT WHERE product_id = 11;
SELECT * FROM dbo.BRANCH_PRODUCT WHERE product_id = 11;
GO

-- [Delete - Test 2 - HỢP LỆ - XÓA MỀM] Xóa món 2 (Lẩu nấm thiên nhiên - đã có trong đơn Paid, không có trong đơn Pending)
-- Kỳ vọng: Trả về SOFT_DELETE, cập nhật PRODUCT.is_active = 0 và BRANCH_PRODUCT.stock_available = 0 ở mọi chi nhánh
EXEC dbo.sp_Product_Delete @product_id = 2;

SELECT product_id, name, base_price, is_active FROM dbo.PRODUCT WHERE product_id = 2;
SELECT branch_id, product_id, stock_available FROM dbo.BRANCH_PRODUCT WHERE product_id = 2;
GO

-- [Delete - Test 3 - VI PHẠM - CHẶN XÓA] Xóa món 3 (Lẩu bò Wagyu - đang nằm trong đơn chưa thanh toán order_id = 16, status = 'Pending')
-- Kỳ vọng: Báo lỗi Msg 50001 - Món "Lẩu bò Wagyu" đang có trong 1 đơn chưa thanh toán, không thể xóa.
EXEC dbo.sp_Product_Delete @product_id = 3;
GO

-- [Delete - Test 4 - VI PHẠM] Xóa món không tồn tại (@product_id = 99999)
-- Kỳ vọng: Báo lỗi Msg 50001 - Không tìm thấy món có mã 99999.
EXEC dbo.sp_Product_Delete @product_id = 99999;
GO
