-- BTL2 - Nhóm 8 - Dữ liệu mẫu
USE RestaurantChainDB;
GO

-- ===== Hạng thành viên
INSERT INTO [RANK] (name, min_points) VALUES
    (N'Thành viên', 0),
    (N'Bạc', 200),
    (N'Vàng', 500),
    (N'Bạch kim', 1000),
    (N'Kim cương', 2000);

-- ===== Người dùng
INSERT INTO USERS (last_name, first_name, phone, email, password) VALUES
    (N'Nguyễn Văn', N'An', N'0901000001', N'an.nguyen@membau.vn', N'Membau@123'),
    (N'Trần Thị', N'Bình', N'0901000002', N'binh.tran@membau.vn', N'Membau@123'),
    (N'Lê Hoàng', N'Cường', N'0901000003', N'cuong.le@membau.vn', N'Membau@123'),
    (N'Phạm Thị', N'Dung', N'0901000004', N'dung.pham@membau.vn', N'Membau@123'),
    (N'Hoàng Văn', N'Em', N'0901000005', N'em.hoang@membau.vn', N'Membau@123'),
    (N'Đỗ Thị', N'Giang', N'0901000006', N'giang.do@membau.vn', N'Membau@123'),
    (N'Vũ Minh', N'Hải', N'0901000007', N'hai.vu@membau.vn', N'Membau@123'),
    (N'Bùi Thị', N'Hoa', N'0901000008', N'hoa.bui@membau.vn', N'Membau@123'),
    (N'Đặng Văn', N'Khánh', N'0901000009', N'khanh.dang@membau.vn', N'Membau@123'),
    (N'Ngô Thị', N'Mai', N'0901000010', N'mai.ngo@membau.vn', N'Membau@123'),
    (N'Phan Văn', N'Nam', N'0901000011', N'nam.phan@membau.vn', N'Membau@123'),
    (N'Trịnh Thị', N'Oanh', N'0901000012', N'oanh.trinh@membau.vn', N'Membau@123'),
    (N'Lý Văn', N'Phúc', N'0901000013', N'phuc.ly@membau.vn', N'Membau@123'),
    (N'Mai Thị', N'Quỳnh', N'0901000014', N'quynh.mai@membau.vn', N'Membau@123'),
    (N'Hồ Văn', N'Sơn', N'0901000015', N'son.ho@membau.vn', N'Membau@123'),
    (N'Phạm Minh', N'Khoa', N'0912345601', N'khoa.pham@gmail.com', N'Membau@123'),
    (N'Võ Thị', N'Lan', N'0912345602', N'lan.vo@gmail.com', N'Membau@123'),
    (N'Đặng Quốc', N'Huy', N'0912345603', N'huy.dang@gmail.com', N'Membau@123'),
    (N'Bùi Thu', N'Trang', N'0912345604', N'trang.bui@gmail.com', N'Membau@123'),
    (N'Lý Gia', N'Bảo', N'0912345605', N'bao.ly@gmail.com', N'Membau@123'),
    (N'Ngô Mỹ', N'Linh', N'09123456066', N'linh.ngo@gmail.com', N'Membau@123');

-- ===== Chi nhánh
INSERT INTO BRANCH (name, building_number, street, city) VALUES
    (N'Membau Quận 1', N'45', N'Lê Lợi', N'TP. Hồ Chí Minh'),
    (N'Membau Quận 3', N'120', N'Võ Văn Tần', N'TP. Hồ Chí Minh'),
    (N'Membau Quận 7', N'15', N'Nguyễn Thị Thập', N'TP. Hồ Chí Minh'),
    (N'Membau Hoàn Kiếm', N'8', N'Hàng Bài', N'Hà Nội'),
    (N'Membau Hải Châu', N'72', N'Bạch Đằng', N'Đà Nẵng');

-- ===== Nhân viên
INSERT INTO EMPLOYEE (user_id, role, status, branch_id, supervisor_id) VALUES
    (1, N'Manager', N'Active', 1, NULL),
    (4, N'Manager', N'Active', 2, NULL),
    (7, N'Manager', N'Active', 3, NULL),
    (10, N'Manager', N'Active', 4, NULL),
    (13, N'Manager', N'Active', 5, NULL),
    (2, N'Staff', N'Active', 1, 1),
    (3, N'Chef', N'Active', 1, 1),
    (5, N'Cashier', N'Active', 2, 4),
    (6, N'Staff', N'Inactive', 2, 4),
    (8, N'Staff', N'Active', 3, 7),
    (9, N'Chef', N'Active', 3, 7),
    (11, N'Staff', N'Active', 4, 10),
    (12, N'Cashier', N'Active', 4, 10),
    (14, N'Staff', N'Active', 5, 13),
    (15, N'Chef', N'Active', 5, 13);

UPDATE BRANCH SET manager_id = 1 WHERE branch_id = 1;
UPDATE BRANCH SET manager_id = 4 WHERE branch_id = 2;
UPDATE BRANCH SET manager_id = 7 WHERE branch_id = 3;
UPDATE BRANCH SET manager_id = 10 WHERE branch_id = 4;
UPDATE BRANCH SET manager_id = 13 WHERE branch_id = 5;

-- ===== Khách hàng
INSERT INTO CUSTOMER (user_id, loyalty_points, rank_id) VALUES
    (16, 1188, 4), (17, 488, 2), (18, 464, 2), (19, 156, 1),
    (20, 181, 1), (21, 70, 1);

-- ===== Bàn ăn
INSERT INTO DINING_TABLE (name, status, qrcode, branch_id) VALUES
    (N'Bàn 01', N'Available', N'QR-CN1-B01', 1),
    (N'Bàn 02', N'Occupied', N'QR-CN1-B02', 1),
    (N'Bàn 03', N'Available', N'QR-CN1-B03', 1),
    (N'Bàn 01', N'Available', N'QR-CN2-B01', 2),
    (N'Bàn 02', N'Reserved', N'QR-CN2-B02', 2),
    (N'Bàn 01', N'Available', N'QR-CN3-B01', 3),
    (N'Bàn 02', N'Available', N'QR-CN3-B02', 3),
    (N'Bàn 01', N'Occupied', N'QR-CN4-B01', 4),
    (N'Bàn 02', N'Available', N'QR-CN4-B02', 4),
    (N'Bàn 03', N'Available', N'QR-CN4-B03', 4),
    (N'Bàn 01', N'Available', N'QR-CN5-B01', 5),
    (N'Bàn 02', N'Maintenance', N'QR-CN5-B02', 5);

INSERT INTO EMPLOYEE_TABLE (user_id, table_id) VALUES
    (2, 1), (2, 2), (2, 3), (5, 4), (5, 5), (8, 6), (8, 7), (11, 8),
    (11, 9), (12, 10), (14, 11), (14, 12);

-- ===== Ca làm việc và phân ca
INSERT INTO SHIFT (work_date, start_time, end_time, branch_id) VALUES
    (N'2026-12-04', N'09:00', N'15:00', 1),
    (N'2026-12-04', N'15:00', N'22:00', 1),
    (N'2026-12-04', N'09:00', N'15:00', 2),
    (N'2026-12-04', N'15:00', N'22:00', 2),
    (N'2026-12-04', N'09:00', N'15:00', 3),
    (N'2026-12-04', N'15:00', N'22:00', 3),
    (N'2026-12-04', N'09:00', N'15:00', 4),
    (N'2026-12-04', N'15:00', N'22:00', 4),
    (N'2026-12-04', N'09:00', N'15:00', 5),
    (N'2026-12-04', N'15:00', N'22:00', 5);

INSERT INTO EMPLOYEE_SHIFT (user_id, shift_id) VALUES
    (1, 1), (2, 1), (3, 1), (2, 2), (3, 2), (4, 3), (5, 3), (5, 4),
    (7, 5), (8, 5), (9, 5), (8, 6), (9, 6), (10, 7), (11, 7), (12, 7),
    (11, 8), (12, 8), (13, 9), (14, 9), (15, 9), (14, 10), (15, 10);

-- ===== Danh mục, sản phẩm, tồn kho
INSERT INTO CATEGORY (name, is_available) VALUES
    (N'Món chính', 1),
    (N'Lẩu', 1),
    (N'Món nhúng lẩu', 1),
    (N'Đồ uống', 1),
    (N'Tráng miệng', 1),
    (N'Món theo mùa', 0);

INSERT INTO PRODUCT (name, base_price, image) VALUES
    (N'Lẩu Thái Tomyum', 329000, N'images/lau-thai-tomyum.jpg'),
    (N'Lẩu nấm thiên nhiên', 289000, N'images/lau-nam.jpg'),
    (N'Lẩu bò Wagyu', 459000, N'images/lau-bo-wagyu.jpg'),
    (N'Bò Mỹ thái lát', 159000, N'images/bo-my.jpg'),
    (N'Tôm sú tươi', 139000, N'images/tom-su.jpg'),
    (N'Viên thả lẩu thập cẩm', 89000, N'images/vien-tha-lau.jpg'),
    (N'Rau nấm tổng hợp', 69000, N'images/rau-nam.jpg'),
    (N'Trà đào cam sả', 45000, N'images/tra-dao.jpg'),
    (N'Nước ép dưa hấu', 39000, N'images/ep-dua-hau.jpg'),
    (N'Bia Tiger lon', 32000, N'images/bia-tiger.jpg'),
    (N'Kem trà xanh', 35000, N'images/kem-tra-xanh.jpg'),
    (N'Chè khúc bạch', 39000, N'images/che-khuc-bach.jpg'),
    (N'Lẩu cua đồng mùa thu', 349000, N'images/lau-cua-dong.jpg');

INSERT INTO CATEGORY_PRODUCT (category_id, product_id) VALUES
    (2, 1), (2, 2), (2, 3), (3, 4), (1, 4), (3, 5), (3, 6), (3, 7),
    (4, 8), (4, 9), (4, 10), (5, 11), (5, 12), (6, 13);

INSERT INTO BRANCH_PRODUCT (branch_id, product_id, stock_available) VALUES
    (1, 1, 80), (1, 2, 93), (1, 3, 15), (1, 4, 119), (1, 5, 132),
    (1, 6, 145), (1, 7, 68), (1, 8, 81), (1, 9, 94), (1, 10, 107),
    (1, 11, 120), (1, 12, 133), (1, 13, 20), (2, 1, 87), (2, 2, 100),
    (2, 4, 126), (2, 5, 139), (2, 6, 62), (2, 7, 75), (2, 8, 88),
    (2, 9, 101), (2, 10, 0), (2, 11, 127), (2, 12, 140), (3, 1, 94),
    (3, 2, 107), (3, 4, 133), (3, 5, 146), (3, 6, 69), (3, 7, 82),
    (3, 8, 95), (3, 9, 108), (3, 10, 121), (3, 11, 134), (3, 12, 147),
    (4, 1, 101), (4, 2, 114), (4, 3, 10), (4, 4, 140), (4, 5, 63),
    (4, 6, 76), (4, 7, 89), (4, 8, 102), (4, 9, 115), (4, 10, 128),
    (4, 11, 141), (4, 12, 64), (5, 1, 108), (5, 2, 121), (5, 4, 147),
    (5, 5, 70), (5, 6, 83), (5, 7, 96), (5, 8, 109), (5, 9, 122),
    (5, 10, 135), (5, 11, 148), (5, 12, 71);

INSERT INTO PRODUCT_OPTION (name) VALUES
    (N'Mức cay'),
    (N'Kích cỡ nồi lẩu'),
    (N'Lượng đá'),
    (N'Lượng đường'),
    (N'Nước chấm');

INSERT INTO PRODUCT_VARIANT (product_option_id, product_variant_id, name) VALUES
    (1, 1, N'Không cay'),
    (1, 2, N'Cay vừa'),
    (1, 3, N'Cay nhiều'),
    (2, 1, N'Nhỏ (2 người)'),
    (2, 2, N'Vừa (4 người)'),
    (2, 3, N'Lớn (6 người)'),
    (3, 1, N'Không đá'),
    (3, 2, N'Ít đá'),
    (3, 3, N'Bình thường'),
    (4, 1, N'Không đường'),
    (4, 2, N'Ít đường'),
    (4, 3, N'Bình thường'),
    (5, 1, N'Muối ớt xanh'),
    (5, 2, N'Sa tế'),
    (5, 3, N'Nước tương');

INSERT INTO PRODUCT_APPLIED_OPTION (product_id, product_option_id) VALUES
    (1, 1), (1, 2), (2, 1), (2, 2), (3, 1), (3, 2), (13, 1), (13, 2),
    (4, 5), (5, 5), (8, 3), (8, 4), (9, 3), (9, 4), (10, 3);

-- ===== Khuyến mãi
INSERT INTO PROMOTION (name, condition, start_date, end_date) VALUES
    (N'Chào tháng 10', N'Áp dụng cho hóa đơn từ 500.000đ', N'2026-10-01', N'2026-10-31'),
    (N'Black Friday', N'Áp dụng cho mọi hóa đơn', N'2026-11-20', N'2026-11-30'),
    (N'Khai trương Quận 7', N'Chỉ áp dụng tại chi nhánh Quận 7', N'2026-11-01', N'2026-12-31'),
    (N'Ưu đãi hội viên Vàng', N'Dành cho khách hạng Vàng trở lên', N'2026-11-01', N'2027-01-31'),
    (N'Mùa lễ hội cuối năm', N'Giảm 10% (tối đa 100.000đ) và cộng 20 điểm', N'2026-12-01', N'2026-12-31'),
    (N'Tết Dương lịch 2027', N'Tặng điểm thưởng, không giảm tiền', N'2027-01-01', N'2027-01-05');

INSERT INTO PROMOTION_BRANCH (promotion_id, branch_id) VALUES
    (1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 4), (3, 3), (4, 1),
    (4, 2), (4, 3), (5, 1), (5, 2), (5, 4), (6, 1), (6, 4);

INSERT INTO PROMOTION_RANK (promotion_id, rank_id, discount_percent, max_discount, bonus_points) VALUES
    (1, 1, 5, 50000, 0), (1, 2, 5, 50000, 0), (1, 4, 10, 100000, 0),
    (2, 2, 10, 100000, 0), (2, 3, 12, 150000, 0), (2, 4, 15, 200000, 0),
    (3, 1, 20, 200000, 0), (3, 2, 20, 200000, 0),
    (4, 3, 15, 300000, 50), (4, 4, 18, 300000, 50),
    (4, 5, 20, 300000, 50), (5, 1, 10, 100000, 20),
    (5, 2, 10, 100000, 20), (6, 4, 0, 0, 100), (6, 5, 0, 0, 100);

-- ===== Phiên ăn
INSERT INTO DINING_SESSION (status, table_id, customer_id) VALUES
    (N'Completed', 1, 16),
    (N'Completed', 4, 17),
    (N'Completed', 8, 20),
    (N'Completed', 11, 19),
    (N'Completed', 6, 18),
    (N'Completed', 2, 16),
    (N'Completed', 9, 20),
    (N'Completed', 5, 17),
    (N'Completed', 1, 16),
    (N'Cancelled', 11, 21),
    (N'Completed', 7, 18),
    (N'Completed', 3, 19),
    (N'Completed', 10, 21),
    (N'Active', 2, 16),
    (N'Active', 8, 20);

-- ===== Đơn hàng
INSERT INTO ORDERS (status, created_at, session_id, promotion_id, total_amount) VALUES
    (N'Paid', N'2026-10-05 12:10', 1, 1, 4475000),
    (N'Paid', N'2026-10-12 18:30', 2, 1, 2055000),
    (N'Paid', N'2026-10-18 19:05', 3, NULL, 934000),
    (N'Paid', N'2026-10-25 12:40', 4, NULL, 784000),
    (N'Paid', N'2026-11-02 18:15', 5, 3, 2709000),
    (N'Paid', N'2026-11-08 19:00', 6, NULL, 2192000),
    (N'Paid', N'2026-11-08 20:10', 6, NULL, 1137000),
    (N'Paid', N'2026-11-15 18:45', 7, NULL, 883000),
    (N'Paid', N'2026-11-22 19:20', 8, 2, 2826000),
    (N'Paid', N'2026-11-25 18:00', 9, 2, 4079000),
    (N'Cancelled', N'2026-11-25 19:30', 9, NULL, 156000),
    (N'Cancelled', N'2026-11-28 12:00', 10, NULL, 419000),
    (N'Paid', N'2026-11-29 19:10', 11, 3, 1935000),
    (N'Paid', N'2026-12-01 18:30', 12, 5, 782000),
    (N'Paid', N'2026-12-02 12:15', 13, NULL, 705000),
    (N'Pending', N'2026-12-03 06:00', 14, NULL, 867000),
    (N'Pending', N'2026-12-03 06:00', 15, NULL, 476000);

INSERT INTO ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id) VALUES
    (1, 1, 4, 329000, 1), (1, 2, 12, 159000, 4), (1, 3, 9, 139000, 5),
    (2, 1, 3, 289000, 2), (2, 2, 6, 159000, 4), (2, 3, 6, 39000, 12),
    (3, 1, 1, 329000, 1), (3, 2, 3, 159000, 4), (3, 3, 4, 32000, 10),
    (4, 1, 1, 289000, 2), (4, 2, 3, 139000, 5), (4, 3, 2, 39000, 12),
    (5, 1, 3, 329000, 1), (5, 2, 8, 159000, 4), (5, 3, 10, 45000, 8),
    (6, 1, 2, 459000, 3), (6, 2, 6, 159000, 4), (6, 3, 10, 32000, 10),
    (7, 1, 4, 159000, 4), (7, 2, 3, 89000, 6), (7, 3, 6, 39000, 12),
    (8, 1, 1, 289000, 2), (8, 2, 3, 159000, 4), (8, 3, 3, 39000, 9),
    (9, 1, 4, 329000, 1), (9, 2, 6, 159000, 4), (9, 3, 4, 139000, 5),
    (10, 1, 3, 459000, 3), (10, 2, 10, 159000, 4),
    (10, 3, 8, 139000, 5), (11, 1, 4, 39000, 12), (12, 1, 1, 329000, 1),
    (12, 2, 2, 45000, 8), (13, 1, 3, 289000, 2), (13, 2, 5, 159000, 4),
    (13, 3, 7, 39000, 9), (14, 1, 1, 329000, 1), (14, 2, 2, 159000, 4),
    (14, 3, 3, 45000, 8), (15, 1, 1, 289000, 2), (15, 2, 2, 139000, 5),
    (15, 3, 2, 69000, 7), (16, 1, 1, 459000, 3), (16, 2, 2, 159000, 4),
    (16, 3, 2, 45000, 8), (17, 1, 1, 329000, 1), (17, 2, 1, 69000, 7),
    (17, 3, 2, 39000, 9);

INSERT INTO ORDER_DETAIL_VARIANT (order_id, orderdetail_id, product_option_id, product_variant_id) VALUES
    (1, 1, 1, 1), (2, 1, 1, 2), (3, 1, 1, 3), (4, 1, 1, 1),
    (5, 1, 1, 2), (6, 1, 1, 3), (7, 1, 5, 2), (8, 1, 1, 2),
    (9, 1, 1, 3), (10, 1, 1, 1), (12, 1, 1, 3), (13, 1, 1, 1),
    (14, 1, 1, 2), (15, 1, 1, 3), (16, 1, 1, 1), (17, 1, 1, 2);

GO

