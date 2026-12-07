SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- ============================================================================
-- TRIGGER R1: trg_Employee_CheckSupervisor
-- Bảng: EMPLOYEE (AFTER INSERT, UPDATE)
-- Ràng buộc: Người giám sát phải có role = 'Manager' và làm cùng chi nhánh
--            với nhân viên được giám sát.
-- ============================================================================
IF OBJECT_ID('dbo.trg_Employee_CheckSupervisor', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_Employee_CheckSupervisor;
GO

CREATE TRIGGER dbo.trg_Employee_CheckSupervisor
ON dbo.EMPLOYEE
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    -- Bỏ qua nếu không có dòng nào bị tác động
    IF NOT EXISTS (SELECT 1 FROM inserted)
        RETURN;

    -- Kiểm tra cả trường hợp thêm/sửa nhân viên (có supervisor_id)
    -- lẫn trường hợp cập nhật role hoặc branch_id của chính người giám sát
    IF EXISTS (
        SELECT 1
        FROM dbo.EMPLOYEE emp
        INNER JOIN dbo.EMPLOYEE sup
            ON emp.supervisor_id = sup.user_id
        WHERE (
            emp.user_id IN (SELECT user_id FROM inserted)
            OR sup.user_id IN (SELECT user_id FROM inserted)
        )
        AND (
            sup.role <> 'Manager'
            OR emp.branch_id IS NULL
            OR sup.branch_id IS NULL
            OR emp.branch_id <> sup.branch_id
        )
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, N'Vi phạm ràng buộc R1: Người giám sát phải có vai trò Manager và làm việc cùng chi nhánh với nhân viên được giám sát.', 1;
    END
END;
GO


-- ============================================================================
-- TRIGGER R5: trg_OrderDetail_ValidateItem
-- Bảng: ORDER_DETAIL (AFTER INSERT, UPDATE)
-- Ràng buộc: Chỉ được thêm món vào đơn khi:
--   (1) Món đang bán (PRODUCT.is_active = 1)
--   (2) Có ít nhất 1 danh mục đang khả dụng (CATEGORY.is_available = 1)
--   (3) Số lượng đặt (quantity) <= tồn kho (BRANCH_PRODUCT.stock_available)
--       tại chi nhánh của phiên ăn
--   (4) Đơn giá lúc thêm (price_at_time) phải bằng giá gốc (base_price) của món
-- ============================================================================
IF OBJECT_ID('dbo.trg_OrderDetail_ValidateItem', 'TR') IS NOT NULL
    DROP TRIGGER dbo.trg_OrderDetail_ValidateItem;
GO

CREATE TRIGGER dbo.trg_OrderDetail_ValidateItem
ON dbo.ORDER_DETAIL
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF NOT EXISTS (SELECT 1 FROM inserted)
        RETURN;

    -- 1. Kiểm tra món đang bán (is_active = 1)
    IF EXISTS (
        SELECT 1
        FROM inserted i
        INNER JOIN dbo.PRODUCT p
            ON i.product_id = p.product_id
        WHERE p.is_active <> 1
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, N'Vi phạm ràng buộc R5: Món ăn đã ngừng bán (is_active = 0), không thể thêm hoặc cập nhật trong đơn hàng.', 1;
    END

    -- 2. Kiểm tra món có ít nhất 1 danh mục đang khả dụng (is_available = 1)
    IF EXISTS (
        SELECT 1
        FROM inserted i
        WHERE NOT EXISTS (
            SELECT 1
            FROM dbo.CATEGORY_PRODUCT cp
            INNER JOIN dbo.CATEGORY c
                ON cp.category_id = c.category_id
            WHERE cp.product_id = i.product_id
              AND c.is_available = 1
        )
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, N'Vi phạm ràng buộc R5: Món ăn không thuộc danh mục nào đang khả dụng (is_available = 1).', 1;
    END

    -- 3. Kiểm tra quantity <= tồn kho tại chi nhánh của phiên ăn
    IF EXISTS (
        SELECT 1
        FROM (
            SELECT DISTINCT i.order_id, i.product_id
            FROM inserted i
        ) target
        INNER JOIN dbo.ORDERS o
            ON target.order_id = o.order_id
        INNER JOIN dbo.DINING_SESSION ds
            ON o.session_id = ds.session_id
        INNER JOIN dbo.DINING_TABLE dt
            ON ds.table_id = dt.table_id
        INNER JOIN (
            SELECT order_id, product_id, SUM(quantity) AS total_qty
            FROM dbo.ORDER_DETAIL
            GROUP BY order_id, product_id
        ) od_sum
            ON od_sum.order_id = target.order_id
           AND od_sum.product_id = target.product_id
        LEFT JOIN dbo.BRANCH_PRODUCT bp
            ON bp.branch_id = dt.branch_id
           AND bp.product_id = target.product_id
        WHERE od_sum.total_qty > ISNULL(bp.stock_available, 0)
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, N'Vi phạm ràng buộc R5: Số lượng món đặt vượt quá số lượng tồn kho hiện có tại chi nhánh.', 1;
    END

    -- 4. Kiểm tra price_at_time phải bằng base_price của món lúc thêm
    --    (Khi UPDATE, chỉ kiểm tra lại nếu dòng bị sửa price_at_time hoặc đổi product_id,
    --     để việc cập nhật quantity của món đã đặt không bị lỗi nếu giá gốc món đổi sau đó)
    IF EXISTS (
        SELECT 1
        FROM inserted i
        INNER JOIN dbo.PRODUCT p
            ON i.product_id = p.product_id
        LEFT JOIN deleted d
            ON i.order_id = d.order_id
           AND i.orderdetail_id = d.orderdetail_id
        WHERE (
            d.orderdetail_id IS NULL
            OR i.price_at_time <> d.price_at_time
            OR i.product_id <> d.product_id
        )
        AND i.price_at_time <> p.base_price
    )
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, N'Vi phạm ràng buộc R5: Đơn giá lúc thêm (price_at_time) phải bằng giá gốc hiện tại (base_price) của món ăn.', 1;
    END
END;
GO