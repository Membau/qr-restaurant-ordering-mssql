-- HƯỚNG DẪN SỬ DỤNG TRONG SSMS:
-- 1. Chạy trước các file nền theo thứ tự:
--    BTL2_create_tables.sql -> BTL2_insert_sample_data.sql -> 02_triggers_Kpa_Bin.sql
-- 2. Bôi đen (highlight) TỪNG KHỐI QUERY bên dưới và nhấn F5 (Execute).
-- 3. Mỗi khối đều tự đủ dữ liệu, KHÔNG dùng TRY...CATCH để SSMS hiển thị
--    trực tiếp bảng kết quả (ca ĐÚNG) hoặc thông báo lỗi đỏ (ca VI PHẠM).
-- ============================================================================

USE RestaurantChainDB;
GO

-- ============================================================================
-- PHẦN 1: KIỂM THỬ TRIGGER R4 (trg_Orders_CheckActiveSession - Bảng ORDERS)
-- Ràng buộc: Chỉ được tạo đơn hàng khi phiên ăn đang 'Active'.
-- ============================================================================

-- [R4 - Test 1 - HỢP LỆ] Tạo đơn mới cho phiên ăn 14 (đang 'Active', bàn 2 chi nhánh 1, khách 16)
INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 10:00:00', 14, NULL);

SELECT TOP 1 * FROM dbo.ORDERS ORDER BY order_id DESC;
GO

-- [R4 - Dọn dữ liệu Test 1] Xóa đơn vừa tạo ở Test 1 để giữ sạch dữ liệu mẫu (tùy chọn chạy)
DELETE FROM dbo.ORDERS
WHERE session_id = 14 AND created_at = '2026-12-03 10:00:00';
GO

-- [R4 - Test 2 - VI PHẠM] Tạo đơn cho phiên ăn 1 (đã 'Completed')
-- Kỳ vọng: Báo lỗi Msg 50001 - Vi phạm ràng buộc R4
INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 10:00:00', 1, NULL);
GO


-- ============================================================================
-- PHẦN 2: KIỂM THỬ TRIGGER 2.2.1 (trg_Orders_CheckPromotion - Bảng ORDERS)
-- Ràng buộc: Đơn có promotion_id khác NULL phải thỏa 3 điều kiện:
-- (1) Ngày tạo đơn nằm trong [start_date, end_date] của CTKM
-- (2) Chi nhánh của đơn có trong PROMOTION_BRANCH
-- (3) Phiên ăn có khách thành viên và hạng khách thuộc PROMOTION_RANK
-- ============================================================================

-- [2.2.1 - Test 1 - HỢP LỆ] Đơn ngày 03/12/2026, phiên 15 (CN 4 Hoàn Kiếm, khách 20 hạng Thành viên), dùng CTKM 5 (Mùa lễ hội cuối năm)
-- CTKM 5: hiệu lực 01/12-31/12/2026, áp dụng CN 1, 2, 4 và hạng Thành viên, Bạc -> thỏa cả 3 điều kiện
INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 11:00:00', 15, 5);

SELECT TOP 1 * FROM dbo.ORDERS ORDER BY order_id DESC;
GO

-- [2.2.1 - Dọn dữ liệu Test 1] Xóa đơn vừa tạo ở Test 1 (tùy chọn chạy)
DELETE FROM dbo.ORDERS
WHERE session_id = 15 AND created_at = '2026-12-03 11:00:00';
GO

-- [2.2.1 - Test 2 - VI PHẠM] Áp dụng CTKM 1 (Chào tháng 10 - đã hết hạn 31/10/2026) cho đơn ngày 03/12/2026
-- Kỳ vọng: Báo lỗi Msg 50001 - CTKM "Chào tháng 10" không có hiệu lực vào ngày tạo đơn (áp dụng từ 01/10/2026 đến 31/10/2026).
INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 11:00:00', 14, 1);
GO

-- [2.2.1 - Test 3 - VI PHẠM] Phiên 14 ở Chi nhánh 1 nhưng áp dụng CTKM 3 (Khai trương Quận 7 - chỉ áp dụng CN 3)
-- Kỳ vọng: Báo lỗi Msg 50001 - CTKM "Khai trương Quận 7" không áp dụng tại chi nhánh "Membau Quận 1"
INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 11:00:00', 14, 3);
GO

-- [2.2.1 - Test 4 - VI PHẠM] Khách 19 (hạng Thành viên) mở phiên tại Bàn 03 - CN 1 rồi áp dụng CTKM 4 (Ưu đãi hội viên Vàng - chỉ từ hạng Vàng trở lên)
-- CTKM 4: hiệu lực 01/11/2026-31/01/2027 và áp dụng CN 1 -> chỉ vi phạm điều kiện (3) về hạng.
-- (Không dùng phiên 15 vì phiên 15 ở CN 4, nằm ngoài CN của CTKM 4 -> trigger sẽ báo lỗi chi nhánh trước.)
-- Phiên tạm nằm trong transaction: trigger ROLLBACK sẽ hủy luôn phiên này, dữ liệu mẫu giữ nguyên.
-- Kỳ vọng: Báo lỗi Msg 50001 - Khách hạng Thành viên không được hưởng CTKM "Ưu đãi hội viên Vàng".
BEGIN TRANSACTION;

INSERT INTO dbo.DINING_SESSION (status, table_id, customer_id)
VALUES ('Active', 3, 19);

INSERT INTO dbo.ORDERS (status, created_at, session_id, promotion_id)
VALUES ('Pending', '2026-12-03 11:00:00', SCOPE_IDENTITY(), 4);

COMMIT TRANSACTION;
GO

-- [2.2.1 - Kiểm tra sau Test 4] Không còn phiên tạm nào ở Bàn 03 (kỳ vọng: 0 dòng)
SELECT * FROM dbo.DINING_SESSION WHERE table_id = 3 AND status = 'Active';
GO


-- ============================================================================
-- PHẦN 3: KIỂM THỬ TRIGGER 2.2.2 (trg_OrderDetail_TotalAmount & trg_Orders_LoyaltyPoints)
-- Ràng buộc: Tự động tính ORDERS.total_amount và CUSTOMER.loyalty_points
-- ============================================================================

-- [2.2.2 - Xem trạng thái ban đầu] Đơn 17 (Pending, total_amount = 476.000đ) và Khách 20 (loyalty_points = 181)
SELECT order_id, status, total_amount FROM dbo.ORDERS WHERE order_id = 17;
SELECT user_id, loyalty_points FROM dbo.CUSTOMER WHERE user_id = 20;
GO

-- [2.2.2 - Test 1 - INSERT ORDER_DETAIL] Thêm món 8 (Trà đào cam sả, giá 45.000đ, SL = 2 -> +90.000đ) vào đơn 17
-- Kỳ vọng: total_amount của đơn 17 tự động tăng từ 476.000đ -> 566.000đ
INSERT INTO dbo.ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id)
VALUES (17, 4, 2, 45000, 8);

SELECT order_id, status, total_amount FROM dbo.ORDERS WHERE order_id = 17;
GO

-- [2.2.2 - Test 2 - UPDATE ORDER_DETAIL] Sửa số lượng dòng vừa thêm từ 2 lên 4 (+90.000đ)
-- Kỳ vọng: total_amount của đơn 17 tự động tăng từ 566.000đ -> 656.000đ
UPDATE dbo.ORDER_DETAIL
SET quantity = 4
WHERE order_id = 17 AND orderdetail_id = 4;

SELECT order_id, status, total_amount FROM dbo.ORDERS WHERE order_id = 17;
GO

-- [2.2.2 - Test 3 - DELETE ORDER_DETAIL] Xóa dòng vừa thêm khỏi đơn 17
-- Kỳ vọng: total_amount của đơn 17 tự động giảm về lại 476.000đ
DELETE FROM dbo.ORDER_DETAIL
WHERE order_id = 17 AND orderdetail_id = 4;

SELECT order_id, status, total_amount FROM dbo.ORDERS WHERE order_id = 17;
GO

-- [2.2.2 - Test 4 - Thanh toán đơn ('Paid')] Chuyển đơn 17 (476.000đ) sang 'Paid'
-- Kỳ vọng: loyalty_points của Khách 20 tăng thêm FLOOR(476.000 / 10.000) = 47 điểm (từ 181 -> 229)
UPDATE dbo.ORDERS
SET status = 'Paid'
WHERE order_id = 17;

SELECT user_id, loyalty_points FROM dbo.CUSTOMER WHERE user_id = 20;
GO

-- [2.2.2 - Test 5 - Hoàn tác về 'Pending'] Chuyển lại đơn 17 về 'Pending' để khôi phục dữ liệu mẫu
-- Kỳ vọng: loyalty_points của Khách 20 tự động giảm về lại 181 điểm ban đầu
UPDATE dbo.ORDERS
SET status = 'Pending'
WHERE order_id = 17;

SELECT user_id, loyalty_points FROM dbo.CUSTOMER WHERE user_id = 20;
GO