USE RestaurantChainDB;
GO
-- Truyền tham số theo tên: chỉ ghi những tiêu chí muốn lọc,
EXEC sp_Product_Search @keyword = N'lẩu', @branch_id = 1,
    @sort_by = 'price', @sort_dir = 'DESC';
-- Không truyền gì: lấy tất cả món đang bán,
EXEC sp_Product_Search;
-- Chỉ lọc theo danh mục
EXEC sp_Product_Search @category_name = N'Tráng miệng';
-- Lọc theo khoảng giá, sắp theo giá tăng dần
EXEC sp_Product_Search @min_price = 50000, @max_price = 200000,
    @sort_by = 'price';
EXEC sp_Product_Search @keyword = N'Lẩu', @sort_by = 'name', @sort_dir = 'ASC';
