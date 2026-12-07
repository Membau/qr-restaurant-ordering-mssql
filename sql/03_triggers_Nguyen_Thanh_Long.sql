/* =====================================================================
   BTL2 - Nhóm 8 - Hệ thống quản lý chuỗi nhà hàng
   File 02: TRIGGER R2 & R6 (Người viết: Nguyễn Thành Long)
   ===================================================================== */
USE RestaurantChainDB;
GO

/* ---------------------------------------------------------------------
   R2: Nhân viên chỉ được phân công phục vụ bàn thuộc chi nhánh mình làm việc
   Bảng: EMPLOYEE_TABLE (AFTER INSERT, UPDATE)
   --------------------------------------------------------------------- */
DROP TRIGGER IF EXISTS dbo.trg_EmployeeTable_CheckBranch;
GO

CREATE TRIGGER dbo.trg_EmployeeTable_CheckBranch
ON dbo.EMPLOYEE_TABLE
AFTER INSERT, UPDATE
AS
BEGIN
    IF @@ROWCOUNT = 0 RETURN;
    SET NOCOUNT ON;

    DECLARE @err_msg NVARCHAR(500);

    SELECT TOP 1
        @err_msg = N'Lỗi phân công bàn (R2): Nhân viên mã ' + CAST(i.user_id AS NVARCHAR(10))
                 + N' thuộc chi nhánh ' + CAST(e.branch_id AS NVARCHAR(10)) + N' (' + eb.name + N')'
                 + N' không thể phục vụ ' + t.name + N' (mã bàn ' + CAST(i.table_id AS NVARCHAR(10))
                 + N') thuộc chi nhánh ' + CAST(t.branch_id AS NVARCHAR(10)) + N' (' + tb.name + N').'
    FROM inserted i
    JOIN dbo.EMPLOYEE     e  ON e.user_id    = i.user_id
    JOIN dbo.DINING_TABLE t  ON t.table_id   = i.table_id
    JOIN dbo.BRANCH       eb ON eb.branch_id = e.branch_id
    JOIN dbo.BRANCH       tb ON tb.branch_id = t.branch_id
    WHERE e.branch_id <> t.branch_id;

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END
END;
GO

/* ---------------------------------------------------------------------
   R6: Nhân viên xếp vào ca phải làm việc tại chi nhánh của ca đó
   Bảng: EMPLOYEE_SHIFT (AFTER INSERT, UPDATE)
   --------------------------------------------------------------------- */
DROP TRIGGER IF EXISTS dbo.trg_EmployeeShift_CheckBranch;
GO

CREATE TRIGGER dbo.trg_EmployeeShift_CheckBranch
ON dbo.EMPLOYEE_SHIFT
AFTER INSERT, UPDATE
AS
BEGIN
    IF @@ROWCOUNT = 0 RETURN;
    SET NOCOUNT ON;

    DECLARE @err_msg NVARCHAR(500);

    SELECT TOP 1
        @err_msg = N'Lỗi xếp ca (R6): Nhân viên mã ' + CAST(i.user_id AS NVARCHAR(10))
                 + N' thuộc chi nhánh ' + CAST(e.branch_id AS NVARCHAR(10)) + N' (' + eb.name + N')'
                 + N' không thể xếp vào ca mã ' + CAST(i.shift_id AS NVARCHAR(10))
                 + N' thuộc chi nhánh ' + CAST(s.branch_id AS NVARCHAR(10)) + N' (' + sb.name + N').'
    FROM inserted i
    JOIN dbo.EMPLOYEE e  ON e.user_id    = i.user_id
    JOIN dbo.SHIFT    s  ON s.shift_id   = i.shift_id
    JOIN dbo.BRANCH   eb ON eb.branch_id = e.branch_id
    JOIN dbo.BRANCH   sb ON sb.branch_id = s.branch_id
    WHERE e.branch_id <> s.branch_id;

    IF @err_msg IS NOT NULL
    BEGIN
        ROLLBACK TRANSACTION;
        THROW 50001, @err_msg, 1;
    END
END;
GO