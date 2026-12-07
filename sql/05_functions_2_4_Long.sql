/* =====================================================================
   BTL2 - Nhóm 8 - Hệ thống quản lý chuỗi nhà hàng
   File 05: CÁC HÀM CÂU 2.4 (Người viết: Nguyễn Thành Long)
   ===================================================================== */
USE RestaurantChainDB;
GO

/* ---------------------------------------------------------------------
   2.4a. fn_CalcOrderDiscount (@order_id)
   Hàm scalar tính số tiền giảm giá (VNĐ) của đơn hàng theo CTKM và hạng khách.
   Quy ước trả về:
     -1 : @order_id NULL hoặc không tồn tại
      0 : Đơn không có CTKM, khách vãng lai, hoặc hạng không được giảm tiền
     >0 : Tiền giảm (đã áp dụng trần max_discount nếu max_discount > 0)
   --------------------------------------------------------------------- */
DROP FUNCTION IF EXISTS dbo.fn_CalcOrderDiscount;
GO

CREATE FUNCTION dbo.fn_CalcOrderDiscount (@order_id INT)
RETURNS DECIMAL(12,0)
AS
BEGIN
    -- 1. Kiểm tra tham số đầu vào
    IF @order_id IS NULL OR NOT EXISTS (SELECT 1 FROM dbo.ORDERS WHERE order_id = @order_id)
        RETURN -1;

    -- 2. Lấy CTKM và hạng thành viên của khách
    DECLARE @promotion_id INT;
    DECLARE @customer_id  INT;
    DECLARE @rank_id      INT;

    SELECT
        @promotion_id = o.promotion_id,
        @customer_id  = ds.customer_id,
        @rank_id      = c.rank_id
    FROM dbo.ORDERS o
    JOIN dbo.DINING_SESSION ds ON ds.session_id = o.session_id
    LEFT JOIN dbo.CUSTOMER  c  ON c.user_id     = ds.customer_id
    WHERE o.order_id = @order_id;

    IF @promotion_id IS NULL OR @customer_id IS NULL
        RETURN 0;

    -- 3. Dùng con trỏ duyệt ORDER_DETAIL cộng dồn quantity * price_at_time
    DECLARE @qty         INT;
    DECLARE @price       DECIMAL(12,0);
    DECLARE @order_total DECIMAL(18,2) = 0;

    DECLARE cur_order_detail CURSOR LOCAL FAST_FORWARD FOR
        SELECT quantity, price_at_time
        FROM dbo.ORDER_DETAIL
        WHERE order_id = @order_id;

    OPEN cur_order_detail;
    FETCH NEXT FROM cur_order_detail INTO @qty, @price;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        SET @order_total = @order_total + (@qty * @price);
        FETCH NEXT FROM cur_order_detail INTO @qty, @price;
    END

    CLOSE cur_order_detail;
    DEALLOCATE cur_order_detail;

    -- 4. Tra cứu discount_percent và max_discount trong PROMOTION_RANK
    DECLARE @discount_percent DECIMAL(5,2)  = NULL;
    DECLARE @max_discount     DECIMAL(12,0) = 0;

    SELECT
        @discount_percent = discount_percent,
        @max_discount     = max_discount
    FROM dbo.PROMOTION_RANK
    WHERE promotion_id = @promotion_id
      AND rank_id      = @rank_id;

    IF @discount_percent IS NULL OR @discount_percent <= 0
        RETURN 0;

    -- 5. Tính tiền giảm và áp dụng giới hạn max_discount
    DECLARE @discount_amount DECIMAL(12,0);
    SET @discount_amount = CAST(ROUND(@order_total * @discount_percent / 100.0, 0) AS DECIMAL(12,0));

    IF @max_discount > 0 AND @discount_amount > @max_discount
        SET @discount_amount = @max_discount;

    RETURN @discount_amount;
END;
GO

/* ---------------------------------------------------------------------
   2.4b. fn_CustomersNearNextRank (@max_points_needed)
   Hàm table-valued trả về khách hàng còn thiếu <= @max_points_needed điểm
   để lên hạng thành viên kế tiếp.
   --------------------------------------------------------------------- */
DROP FUNCTION IF EXISTS dbo.fn_CustomersNearNextRank;
GO

CREATE FUNCTION dbo.fn_CustomersNearNextRank (@max_points_needed INT)
RETURNS @Result TABLE (
    customer_id     INT,
    full_name       NVARCHAR(101),
    phone           VARCHAR(11),
    loyalty_points  INT,
    current_rank    NVARCHAR(50),
    next_rank       NVARCHAR(50),
    points_needed   INT
)
AS
BEGIN
    -- 1. Kiểm tra tham số: NULL hoặc <= 0 thì trả bảng rỗng
    IF @max_points_needed IS NULL OR @max_points_needed <= 0
        RETURN;

    -- 2. Khai báo biến và con trỏ duyệt từng khách hàng
    DECLARE @customer_id    INT;
    DECLARE @full_name      NVARCHAR(101);
    DECLARE @phone          VARCHAR(11);
    DECLARE @loyalty_points INT;
    DECLARE @current_rank   NVARCHAR(50);

    DECLARE @next_rank      NVARCHAR(50);
    DECLARE @next_min_pts   INT;
    DECLARE @points_needed  INT;

    DECLARE cur_customer CURSOR LOCAL FAST_FORWARD FOR
        SELECT
            c.user_id,
            u.last_name + N' ' + u.first_name,
            u.phone,
            c.loyalty_points,
            r.name
        FROM dbo.CUSTOMER c
        JOIN dbo.USERS    u ON u.user_id = c.user_id
        JOIN dbo.[RANK]   r ON r.rank_id = c.rank_id;

    OPEN cur_customer;
    FETCH NEXT FROM cur_customer
        INTO @customer_id, @full_name, @phone, @loyalty_points, @current_rank;

    WHILE @@FETCH_STATUS = 0
    BEGIN
        -- Reset biến tránh giữ giá trị vòng trước nếu khách đã ở hạng cao nhất
        SET @next_rank    = NULL;
        SET @next_min_pts = NULL;

        -- 3. Tìm hạng kế tiếp có min_points nhỏ nhất > điểm hiện tại
        SELECT TOP 1
            @next_rank    = name,
            @next_min_pts = min_points
        FROM dbo.[RANK]
        WHERE min_points > @loyalty_points
        ORDER BY min_points ASC;

        -- 4. Kiểm tra điểm còn thiếu <= @max_points_needed thì chèn vào bảng kết quả
        IF @next_rank IS NOT NULL
        BEGIN
            SET @points_needed = @next_min_pts - @loyalty_points;

            IF @points_needed <= @max_points_needed
            BEGIN
                INSERT INTO @Result (
                    customer_id, full_name, phone,
                    loyalty_points, current_rank, next_rank, points_needed
                )
                VALUES (
                    @customer_id, @full_name, @phone,
                    @loyalty_points, @current_rank, @next_rank, @points_needed
                );
            END
        END

        FETCH NEXT FROM cur_customer
            INTO @customer_id, @full_name, @phone, @loyalty_points, @current_rank;
    END

    CLOSE cur_customer;
    DEALLOCATE cur_customer;

    RETURN;
END;
GO