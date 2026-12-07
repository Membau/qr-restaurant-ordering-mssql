/* =====================================================================
   BTL2 - Nhóm 8 - Câu 2.3.1 (Nguyễn Anh Tài, bổ sung STRING_AGG danh mục)
   Thủ tục sp_Product_Search: tìm kiếm món ăn nâng cao, chỉ chứa SELECT.
   ===================================================================== */
USE RestaurantChainDB;
GO

CREATE OR ALTER PROCEDURE dbo.sp_Product_Search
    @keyword        NVARCHAR(100) = NULL,   -- Tên món chứa chuỗi này
    @category_name  NVARCHAR(100) = NULL,   -- Tên danh mục
    @branch_id      INT           = NULL,   -- Chỉ lấy món còn hàng ở chi nhánh này
    @min_price      DECIMAL(12,0) = NULL,
    @max_price      DECIMAL(12,0) = NULL,
    @sort_by        VARCHAR(10)   = 'name', -- 'name' | 'price' | 'stock'
    @sort_dir       VARCHAR(4)    = 'ASC'   -- 'ASC' | 'DESC'
AS
BEGIN
    SET NOCOUNT ON;

    SELECT
        p.product_id,
        p.name        AS product_name,
        p.base_price  AS price,
        p.image,
        STRING_AGG(c.name, N', ') WITHIN GROUP (ORDER BY c.name) AS categories,
        bp.stock_available -- NULL khi không truyền @branch_id
    FROM dbo.PRODUCT p
    JOIN dbo.CATEGORY_PRODUCT cp ON cp.product_id = p.product_id
    JOIN dbo.CATEGORY c          ON c.category_id = cp.category_id
    LEFT JOIN dbo.BRANCH_PRODUCT bp
           ON bp.product_id = p.product_id AND bp.branch_id = @branch_id
    WHERE p.is_active = 1
      AND c.is_available = 1
      AND (@keyword       IS NULL OR p.name LIKE N'%' + @keyword + N'%')
      AND (@category_name IS NULL OR EXISTS (
              SELECT 1
              FROM dbo.CATEGORY_PRODUCT cp2
              JOIN dbo.CATEGORY c2 ON c2.category_id = cp2.category_id
              WHERE cp2.product_id = p.product_id
                AND c2.is_available = 1
                AND c2.name = @category_name
          ))
      AND (@branch_id     IS NULL OR bp.stock_available > 0)
      AND (@min_price     IS NULL OR p.base_price >= @min_price)
      AND (@max_price     IS NULL OR p.base_price <= @max_price)
    GROUP BY p.product_id, p.name, p.base_price, p.image, bp.stock_available
    ORDER BY
        CASE WHEN @sort_by = 'name'  AND @sort_dir = 'ASC'  THEN p.name END ASC,
        CASE WHEN @sort_by = 'name'  AND @sort_dir = 'DESC' THEN p.name END DESC,
        CASE WHEN @sort_by = 'price' AND @sort_dir = 'ASC'  THEN p.base_price END ASC,
        CASE WHEN @sort_by = 'price' AND @sort_dir = 'DESC' THEN p.base_price END DESC,
        CASE WHEN @sort_by = 'stock' AND @sort_dir = 'ASC'  THEN bp.stock_available END ASC,
        CASE WHEN @sort_by = 'stock' AND @sort_dir = 'DESC' THEN bp.stock_available END DESC,
        p.product_id;
END;
GO
