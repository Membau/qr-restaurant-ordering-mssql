/* =====================================================================
   BTL2 - Nhóm 8 - Câu 2.3.2 (Nguyễn Minh Bảo)
   Thủ tục sp_Dashboard_RevenueByBranch: thống kê doanh thu theo chi nhánh
   phục vụ giao diện Dashboard (GROUP BY, HAVING, aggregate functions).
   ===================================================================== */
USE RestaurantChainDB;
GO

CREATE OR ALTER PROCEDURE dbo.sp_Dashboard_RevenueByBranch
    @from_date    DATE,
    @to_date      DATE,
    @city         NVARCHAR(50)  = NULL,
    @min_revenue  DECIMAL(12,0) = 0
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        b.branch_id,
        b.name                              AS branch_name,
        b.city,
        COUNT(DISTINCT ds.session_id)       AS session_count,
        COUNT(o.order_id)                   AS order_count,
        SUM(o.total_amount)                 AS total_revenue,
        CAST(AVG(CAST(o.total_amount AS DECIMAL(18,2))) AS DECIMAL(12,0)) AS avg_order_value
    FROM dbo.BRANCH b
    INNER JOIN dbo.DINING_TABLE dt   ON dt.branch_id  = b.branch_id
    INNER JOIN dbo.DINING_SESSION ds ON ds.table_id   = dt.table_id
    INNER JOIN dbo.ORDERS o          ON o.session_id  = ds.session_id
    WHERE o.status = 'Paid'
      AND CAST(o.created_at AS DATE) >= @from_date
      AND CAST(o.created_at AS DATE) <= @to_date
      AND (@city IS NULL OR b.city = @city)
    GROUP BY b.branch_id, b.name, b.city
    HAVING SUM(o.total_amount) >= ISNULL(@min_revenue, 0)
    ORDER BY total_revenue DESC, b.branch_id ASC;
END;
GO
