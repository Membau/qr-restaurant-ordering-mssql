SET ANSI_NULLS ON;
GO
SET QUOTED_IDENTIFIER ON;
GO

-- ============================================================================
-- 2.1a. sp_Product_Insert - Thêm món ăn mới
-- ============================================================================
IF OBJECT_ID('dbo.sp_Product_Insert', 'P') IS NOT NULL
    DROP PROCEDURE dbo.sp_Product_Insert;
GO

CREATE PROCEDURE dbo.sp_Product_Insert
    @name        NVARCHAR(255),
    @base_price  DECIMAL(18, 2),
    @image       NVARCHAR(255) = NULL,
    @category_id INT           = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @clean_name     NVARCHAR(255);
    DECLARE @clean_image    NVARCHAR(255);
    DECLARE @existing_id    INT;
    DECLARE @new_product_id INT;
    DECLARE @err_msg        NVARCHAR(500);

    -- 1. Kiểm tra @name không được rỗng hoặc chỉ chứa khoảng trắng; dài tối đa 100 ký tự
    SET @clean_name = LTRIM(RTRIM(@name));
    IF @clean_name IS NULL OR LEN(@clean_name) = 0
    BEGIN
        THROW 50001, N'Tên món không được để trống.', 1;
    END

    IF LEN(@clean_name) > 100
    BEGIN
        THROW 50001, N'Tên món không được vượt quá 100 ký tự.', 1;
    END

    -- 2. Kiểm tra tên món chưa tồn tại (không phân biệt hoa thường, kể cả món ngừng bán)
    SELECT TOP 1 @existing_id = product_id
    FROM dbo.PRODUCT
    WHERE LOWER(LTRIM(RTRIM(name))) = LOWER(@clean_name);

    IF @existing_id IS NOT NULL
    BEGIN
        SET @err_msg = N'Món "' + @clean_name + N'" đã tồn tại (mã ' + CAST(@existing_id AS NVARCHAR(20)) + N').';
        THROW 50001, @err_msg, 1;
    END

    -- 3. Kiểm tra giá bán: 0 < @base_price <= 10.000.000
    IF @base_price IS NULL OR @base_price <= 0 OR @base_price > 10000000
    BEGIN
        THROW 50001, N'Giá bán phải lớn hơn 0 và không quá 10.000.000₫.', 1;
    END

    -- 4. Kiểm tra @image (nếu có) phải kết thúc bằng .jpg, .jpeg, .png hoặc .webp
    SET @clean_image = NULLIF(LTRIM(RTRIM(@image)), N'');
    IF @clean_image IS NOT NULL
    BEGIN
        IF (
            LOWER(@clean_image) NOT LIKE N'%.jpg'
            AND LOWER(@clean_image) NOT LIKE N'%.jpeg'
            AND LOWER(@clean_image) NOT LIKE N'%.png'
            AND LOWER(@clean_image) NOT LIKE N'%.webp'
        )
        OR LOWER(@clean_image) IN (N'.jpg', N'.jpeg', N'.png', N'.webp')
        BEGIN
            THROW 50001, N'Định dạng ảnh không hợp lệ. Ảnh phải kết thúc bằng .jpg, .jpeg, .png hoặc .webp.', 1;
        END
    END

    -- 5. Kiểm tra @category_id (nếu có) phải tồn tại và đang khả dụng (is_available = 1)
    IF @category_id IS NOT NULL
    BEGIN
        IF NOT EXISTS (
            SELECT 1
            FROM dbo.CATEGORY
            WHERE category_id = @category_id
              AND is_available = 1
        )
        BEGIN
            SET @err_msg = N'Danh mục ' + CAST(@category_id AS NVARCHAR(20)) + N' không tồn tại hoặc đang tạm ngưng.';
            THROW 50001, @err_msg, 1;
        END
    END

    -- 6. Thêm vào PRODUCT và CATEGORY_PRODUCT trong cùng 1 transaction
    BEGIN TRY
        BEGIN TRANSACTION;

        INSERT INTO dbo.PRODUCT (name, base_price, image, is_active)
        VALUES (
            CAST(@clean_name AS NVARCHAR(100)),
            CAST(@base_price AS DECIMAL(12, 0)),
            @clean_image,
            1
        );

        SET @new_product_id = CAST(SCOPE_IDENTITY() AS INT);

        IF @category_id IS NOT NULL
        BEGIN
            INSERT INTO dbo.CATEGORY_PRODUCT (category_id, product_id)
            VALUES (@category_id, @new_product_id);
        END

        COMMIT TRANSACTION;

        -- Trả về product_id vừa tạo
        SELECT @new_product_id AS product_id;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO


-- ============================================================================
-- 2.1b. sp_Product_Update - Sửa thông tin món ăn
-- ============================================================================
IF OBJECT_ID('dbo.sp_Product_Update', 'P') IS NOT NULL
    DROP PROCEDURE dbo.sp_Product_Update;
GO

CREATE PROCEDURE dbo.sp_Product_Update
    @product_id INT,
    @name       NVARCHAR(255),
    @base_price DECIMAL(18, 2),
    @image      NVARCHAR(255) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @old_name       NVARCHAR(100);
    DECLARE @old_price      DECIMAL(12, 0);
    DECLARE @is_active      BIT;
    DECLARE @clean_name     NVARCHAR(255);
    DECLARE @clean_image    NVARCHAR(255);
    DECLARE @dup_id         INT;
    DECLARE @new_price_fmt  NVARCHAR(30);
    DECLARE @old_price_fmt  NVARCHAR(30);
    DECLARE @err_msg        NVARCHAR(500);

    -- 1. Kiểm tra món phải tồn tại và đang bán (is_active = 1)
    IF @product_id IS NULL
    BEGIN
        THROW 50001, N'Mã món ăn không được để trống.', 1;
    END

    SELECT
        @old_name  = name,
        @old_price = base_price,
        @is_active = is_active
    FROM dbo.PRODUCT
    WHERE product_id = @product_id;

    IF @old_name IS NULL
    BEGIN
        SET @err_msg = N'Không tìm thấy món có mã ' + CAST(@product_id AS NVARCHAR(20)) + N'.';
        THROW 50001, @err_msg, 1;
    END

    IF @is_active = 0
    BEGIN
        SET @err_msg = N'Món "' + @old_name + N'" đã ngừng bán, không thể sửa.';
        THROW 50001, @err_msg, 1;
    END

    -- 2. Kiểm tra @name, @base_price, @image giống thủ tục Insert; tên mới không trùng món khác
    SET @clean_name = LTRIM(RTRIM(@name));
    IF @clean_name IS NULL OR LEN(@clean_name) = 0
    BEGIN
        THROW 50001, N'Tên món không được để trống.', 1;
    END

    IF LEN(@clean_name) > 100
    BEGIN
        THROW 50001, N'Tên món không được vượt quá 100 ký tự.', 1;
    END

    SELECT TOP 1 @dup_id = product_id
    FROM dbo.PRODUCT
    WHERE LOWER(LTRIM(RTRIM(name))) = LOWER(@clean_name)
      AND product_id <> @product_id;

    IF @dup_id IS NOT NULL
    BEGIN
        SET @err_msg = N'Món "' + @clean_name + N'" đã tồn tại (mã ' + CAST(@dup_id AS NVARCHAR(20)) + N').';
        THROW 50001, @err_msg, 1;
    END

    IF @base_price IS NULL OR @base_price <= 0 OR @base_price > 10000000
    BEGIN
        THROW 50001, N'Giá bán phải lớn hơn 0 và không quá 10.000.000₫.', 1;
    END

    SET @clean_image = NULLIF(LTRIM(RTRIM(@image)), N'');
    IF @clean_image IS NOT NULL
    BEGIN
        IF (
            LOWER(@clean_image) NOT LIKE N'%.jpg'
            AND LOWER(@clean_image) NOT LIKE N'%.jpeg'
            AND LOWER(@clean_image) NOT LIKE N'%.png'
            AND LOWER(@clean_image) NOT LIKE N'%.webp'
        )
        OR LOWER(@clean_image) IN (N'.jpg', N'.jpeg', N'.png', N'.webp')
        BEGIN
            THROW 50001, N'Định dạng ảnh không hợp lệ. Ảnh phải kết thúc bằng .jpg, .jpeg, .png hoặc .webp.', 1;
        END
    END

    -- 3. Chống nhập nhầm: giá mới không được chênh quá 50% so với giá hiện tại
    IF ABS(@base_price - @old_price) > (@old_price * 0.5)
    BEGIN
        SET @new_price_fmt = REPLACE(PARSENAME(CONVERT(VARCHAR(30), CAST(@base_price AS MONEY), 1), 2), ',', '.');
        SET @old_price_fmt = REPLACE(PARSENAME(CONVERT(VARCHAR(30), CAST(@old_price AS MONEY), 1), 2), ',', '.');
        SET @err_msg = N'Giá mới (' + @new_price_fmt + N'₫) chênh quá 50% so với giá hiện tại (' + @old_price_fmt + N'₫).';
        THROW 50001, @err_msg, 1;
    END

    -- Thực hiện cập nhật
    BEGIN TRY
        BEGIN TRANSACTION;

        UPDATE dbo.PRODUCT
        SET
            name       = CAST(@clean_name AS NVARCHAR(100)),
            base_price = CAST(@base_price AS DECIMAL(12, 0)),
            image      = @clean_image
        WHERE product_id = @product_id;

        COMMIT TRANSACTION;

        SELECT
            product_id,
            name,
            base_price,
            image,
            is_active
        FROM dbo.PRODUCT
        WHERE product_id = @product_id;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO


-- ============================================================================
-- 2.1c. sp_Product_Delete - Xóa món ăn (Xóa cứng / Xóa mềm)
-- ============================================================================
IF OBJECT_ID('dbo.sp_Product_Delete', 'P') IS NOT NULL
    DROP PROCEDURE dbo.sp_Product_Delete;
GO

CREATE PROCEDURE dbo.sp_Product_Delete
    @product_id INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    DECLARE @prod_name           NVARCHAR(100);
    DECLARE @pending_order_count INT;
    DECLARE @has_order_history   BIT = 0;
    DECLARE @err_msg             NVARCHAR(500);
    DECLARE @info_msg            NVARCHAR(500);

    -- 1. Kiểm tra món có tồn tại không
    IF @product_id IS NULL
    BEGIN
        THROW 50001, N'Mã món ăn không được để trống.', 1;
    END

    SELECT @prod_name = name
    FROM dbo.PRODUCT
    WHERE product_id = @product_id;

    IF @prod_name IS NULL
    BEGIN
        SET @err_msg = N'Không tìm thấy món có mã ' + CAST(@product_id AS NVARCHAR(20)) + N'.';
        THROW 50001, @err_msg, 1;
    END

    -- 2. Kiểm tra món có đang nằm trong đơn chưa thanh toán (ORDERS.status = 'Pending') không
    SELECT @pending_order_count = COUNT(DISTINCT o.order_id)
    FROM dbo.ORDER_DETAIL od
    INNER JOIN dbo.ORDERS o ON od.order_id = o.order_id
    WHERE od.product_id = @product_id
      AND o.status = 'Pending';

    IF @pending_order_count > 0
    BEGIN
        SET @err_msg = N'Món "' + @prod_name + N'" đang có trong '
                     + CAST(@pending_order_count AS NVARCHAR(20))
                     + N' đơn chưa thanh toán, không thể xóa.';
        THROW 50001, @err_msg, 1;
    END

    -- Kiểm tra món đã từng xuất hiện trong lịch sử hóa đơn ('Paid' hoặc 'Cancelled') chưa
    IF EXISTS (
        SELECT 1
        FROM dbo.ORDER_DETAIL
        WHERE product_id = @product_id
    )
    BEGIN
        SET @has_order_history = 1;
    END

    BEGIN TRY
        BEGIN TRANSACTION;

        IF @has_order_history = 1
        BEGIN
            -- 3. Xóa mềm: đặt is_active = 0 và đưa stock_available về 0 ở mọi chi nhánh
            UPDATE dbo.PRODUCT
            SET is_active = 0
            WHERE product_id = @product_id;

            UPDATE dbo.BRANCH_PRODUCT
            SET stock_available = 0
            WHERE product_id = @product_id;

            COMMIT TRANSACTION;

            SET @info_msg = N'Món "' + @prod_name + N'" đã có trong lịch sử hóa đơn nên chỉ được ngừng bán (xóa mềm).';
            PRINT @info_msg;
            SELECT
                N'SOFT_DELETE' AS delete_type,
                @product_id    AS product_id,
                @info_msg      AS message;
        END
        ELSE
        BEGIN
            -- 4. Xóa cứng: xóa ở các bảng liên quan trước rồi xóa ở PRODUCT
            DELETE FROM dbo.CATEGORY_PRODUCT
            WHERE product_id = @product_id;

            DELETE FROM dbo.BRANCH_PRODUCT
            WHERE product_id = @product_id;

            DELETE FROM dbo.PRODUCT_APPLIED_OPTION
            WHERE product_id = @product_id;

            DELETE FROM dbo.PRODUCT
            WHERE product_id = @product_id;

            COMMIT TRANSACTION;

            SET @info_msg = N'Đã xóa vĩnh viễn (xóa cứng) món "' + @prod_name + N'" khỏi hệ thống.';
            PRINT @info_msg;
            SELECT
                N'HARD_DELETE' AS delete_type,
                @product_id    AS product_id,
                @info_msg      AS message;
        END
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION;
        THROW;
    END CATCH
END;
GO