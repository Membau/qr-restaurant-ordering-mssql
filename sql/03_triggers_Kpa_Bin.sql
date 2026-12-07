-- ============================================================================
-- BÀI TẬP LỚN 2 - HỆ THỐNG QUẢN LÝ CHUỖI NHÀ HÀNG (MS SQL SERVER)
-- File: 02_triggers_Kpa_Bin.sql
-- Thành viên thực hiện: Kpă Bin (Nhóm 8)
-- Nội dung: Trigger R4 (3.2), Trigger 2.2.1 (CheckPromotion), Trigger 2.2.2 (Thuộc tính dẫn xuất)
-- Thứ tự chạy: 01_create_tables.sql -> BTL2_insert_sample_data.sql -> file này
-- ============================================================================

USE RestaurantChainDB;
GO

SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- ============================================================================
-- 1. TRIGGER R4: trg_Orders_CheckActiveSession
-- Bảng: ORDERS (AFTER INSERT)
-- Ràng buộc: Chỉ được tạo đơn hàng khi phiên ăn đang 'Active'
-- ============================================================================
IF OBJECT_ID('dbo.trg_Orders_CheckActiveSession', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_Orders_CheckActiveSession;
GO

CREATE TRIGGER dbo.trg_Orders_CheckActiveSession
ON dbo.ORDERS
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM inserted)
        RETURN;

    DECLARE @invalid_session_id INT;
    DECLARE @current_status VARCHAR(15);
    DECLARE @err_msg NVARCHAR(500);

    SELECT TOP 1
        @invalid_session_id = i.session_id,
        @current_status = ds.status
    FROM inserted i
    INNER JOIN dbo.DINING_SESSION ds ON i.session_id = ds.session_id
    WHERE ds.status <> 'Active';

    IF @invalid_session_id IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        SET @err_msg = N'Vi phạm ràng buộc R4: Không thể tạo đơn hàng vì phiên ăn mã '
            + CAST(@invalid_session_id AS NVARCHAR(20))
            + N' đang ở trạng thái ''' + ISNULL(@current_status, N'Không xác định')
            + N''' (chỉ được tạo đơn khi phiên ăn ''Active'').';
        THROW 50001, @err_msg, 1;
    END
END;
GO

-- ============================================================================
-- 2. TRIGGER 2.2.1: trg_Orders_CheckPromotion
-- Bảng: ORDERS (AFTER INSERT, UPDATE)
-- Ràng buộc: Đơn hàng có promotion_id khác NULL chỉ hợp lệ khi:
--   (1) Ngày tạo đơn nằm trong [start_date, end_date] của CTKM
--   (2) Chi nhánh của đơn có trong PROMOTION_BRANCH
--   (3) Phiên ăn có khách thành viên và hạng của khách có trong PROMOTION_RANK
-- ============================================================================
IF OBJECT_ID('dbo.trg_Orders_CheckPromotion', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_Orders_CheckPromotion;
GO

CREATE TRIGGER dbo.trg_Orders_CheckPromotion
ON dbo.ORDERS
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Bỏ qua nếu không có dòng nào áp dụng CTKM
    IF NOT EXISTS (SELECT 1 FROM inserted WHERE promotion_id IS NOT NULL)
        RETURN;

    DECLARE @err_msg NVARCHAR(500);

    -- Điều kiện (1): Ngày tạo đơn phải nằm trong [start_date, end_date] của CTKM
    SELECT TOP 1
        @err_msg = N'CTKM "' + p.name + N'" không có hiệu lực vào ngày tạo đơn (áp dụng từ '
            + CONVERT(NVARCHAR(10), p.start_date, 103) + N' đến '
            + CONVERT(NVARCHAR(10), p.end_date, 103) + N').'
    FROM inserted i
    INNER JOIN dbo.PROMOTION p ON i.promotion_id = p.promotion_id
    WHERE i.promotion_id IS NOT NULL
      AND (CAST(i.created_at AS DATE) < p.start_date
           OR CAST(i.created_at AS DATE) > p.end_date);

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END

    -- Điều kiện (2): Chi nhánh của đơn (ORDERS -> DINING_SESSION -> DINING_TABLE.branch_id) có trong PROMOTION_BRANCH
    SELECT TOP 1
        @err_msg = N'CTKM "' + p.name + N'" không áp dụng tại chi nhánh "' + b.name + N'".'
    FROM inserted i
    INNER JOIN dbo.PROMOTION p ON i.promotion_id = p.promotion_id
    INNER JOIN dbo.DINING_SESSION ds ON i.session_id = ds.session_id
    INNER JOIN dbo.DINING_TABLE dt ON ds.table_id = dt.table_id
    INNER JOIN dbo.BRANCH b ON dt.branch_id = b.branch_id
    WHERE i.promotion_id IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM dbo.PROMOTION_BRANCH pb
          WHERE pb.promotion_id = i.promotion_id
            AND pb.branch_id = dt.branch_id
      );

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END

    -- Điều kiện (3a): Phiên ăn phải có khách thành viên (customer_id IS NOT NULL)
    SELECT TOP 1
        @err_msg = N'CTKM "' + p.name + N'" chỉ áp dụng cho khách hàng thành viên (phiên ăn mã '
            + CAST(ds.session_id AS NVARCHAR(20)) + N' là khách vãng lai).'
    FROM inserted i
    INNER JOIN dbo.PROMOTION p ON i.promotion_id = p.promotion_id
    INNER JOIN dbo.DINING_SESSION ds ON i.session_id = ds.session_id
    WHERE i.promotion_id IS NOT NULL
      AND ds.customer_id IS NULL;

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END

    -- Điều kiện (3b): Hạng của khách hàng phải nằm trong PROMOTION_RANK của CTKM đó
    SELECT TOP 1
        @err_msg = N'Khách hạng ' + r.name + N' không được hưởng CTKM "' + p.name + N'".'
    FROM inserted i
    INNER JOIN dbo.PROMOTION p ON i.promotion_id = p.promotion_id
    INNER JOIN dbo.DINING_SESSION ds ON i.session_id = ds.session_id
    INNER JOIN dbo.CUSTOMER c ON ds.customer_id = c.user_id
    INNER JOIN dbo.[RANK] r ON c.rank_id = r.rank_id
    WHERE i.promotion_id IS NOT NULL
      AND NOT EXISTS (
          SELECT 1
          FROM dbo.PROMOTION_RANK pr
          WHERE pr.promotion_id = i.promotion_id
            AND pr.rank_id = c.rank_id
      );

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END
END;
GO

-- ============================================================================
-- 3. TRIGGER 2.2.2 (Phần 1): trg_OrderDetail_TotalAmount
-- Bảng: ORDER_DETAIL (AFTER INSERT, UPDATE, DELETE)
-- Chức năng: Giữ ORDERS.total_amount = tổng subtotal các món của đơn (0 nếu hết món)
-- ============================================================================
IF OBJECT_ID('dbo.trg_OrderDetail_TotalAmount', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_OrderDetail_TotalAmount;
GO

CREATE TRIGGER dbo.trg_OrderDetail_TotalAmount
ON dbo.ORDER_DETAIL
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM inserted) AND NOT EXISTS (SELECT 1 FROM deleted)
        RETURN;

    -- Gom tất cả order_id bị ảnh hưởng (xử lý được nhiều dòng cùng lúc)
    WITH AffectedOrders AS (
        SELECT order_id FROM inserted
        UNION
        SELECT order_id FROM deleted
    )
    UPDATE o
    SET total_amount = ISNULL((
        SELECT SUM(od.subtotal)
        FROM dbo.ORDER_DETAIL od
        WHERE od.order_id = o.order_id
    ), 0)
    FROM dbo.ORDERS o
    INNER JOIN AffectedOrders ao ON o.order_id = ao.order_id;
    -- Lưu ý: Thao tác UPDATE này trên bảng ORDERS sẽ tự động kích hoạt
    -- nested trigger trg_Orders_LoyaltyPoints nếu đơn đang ở trạng thái 'Paid'.
END;
GO

-- ============================================================================
-- 4. TRIGGER 2.2.2 (Phần 2): trg_Orders_LoyaltyPoints
-- Bảng: ORDERS (AFTER UPDATE, DELETE)
-- Chức năng: Giữ CUSTOMER.loyalty_points = FLOOR(tổng total_amount các đơn 'Paid' / 10000)
-- ============================================================================
IF OBJECT_ID('dbo.trg_Orders_LoyaltyPoints', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_Orders_LoyaltyPoints;
GO

CREATE TRIGGER dbo.trg_Orders_LoyaltyPoints
ON dbo.ORDERS
AFTER UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM deleted)
        RETURN;

    -- Chỉ tính lại khi có thay đổi liên quan đến status, total_amount, session_id hoặc bị xóa đơn
    IF NOT EXISTS (SELECT 1 FROM inserted) -- Trường hợp DELETE
       OR UPDATE(status)
       OR UPDATE(total_amount)
       OR UPDATE(session_id)
    BEGIN
        WITH AffectedCustomers AS (
            SELECT DISTINCT ds.customer_id
            FROM inserted i
            INNER JOIN dbo.DINING_SESSION ds ON i.session_id = ds.session_id
            WHERE ds.customer_id IS NOT NULL
            UNION
            SELECT DISTINCT ds.customer_id
            FROM deleted d
            INNER JOIN dbo.DINING_SESSION ds ON d.session_id = ds.session_id
            WHERE ds.customer_id IS NOT NULL
        )
        UPDATE c
        SET loyalty_points = ISNULL((
            SELECT FLOOR(SUM(o.total_amount) / 10000.0)
            FROM dbo.ORDERS o
            INNER JOIN dbo.DINING_SESSION ds ON o.session_id = ds.session_id
            WHERE ds.customer_id = c.user_id
              AND o.status = 'Paid'
        ), 0)
        FROM dbo.CUSTOMER c
        INNER JOIN AffectedCustomers ac ON c.user_id = ac.customer_id;
    END
END;
GO