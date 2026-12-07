/* =====================================================================
   BTL2 - Nhóm 8 - File 03: DỮ LIỆU MẪU (người viết: A)
   Thứ tự chạy: 01 (bảng) -> 03 (dữ liệu, file này) -> 02 (trigger) -> 04, 05.
   - Chạy NGAY SAU file 01: bảng mới tạo nên cột IDENTITY đánh mã từ 1,
     mã của từng dòng ghi ở chú thích "-- n" cuối dòng.
   - Dữ liệu nhập ở trạng thái cuối cùng (đơn đã Paid, phiên đã Completed...)
     nên phải nạp TRƯỚC khi tạo trigger. total_amount, loyalty_points, rank_id
     đã được tính sẵn đúng quy tắc của trigger 2.2.2 (10.000đ = 1 điểm).
   - Nếu chạy lỗi giữa chừng: chạy lại file 01 rồi chạy lại file này.
   ===================================================================== */
USE RestaurantChainDB;
GO

-- ===== Hạng thành viên
INSERT INTO [RANK] (name, min_points) VALUES
    (N'Thành viên', 0),   -- 1
    (N'Bạc', 200),   -- 2
    (N'Vàng', 500),   -- 3
    (N'Bạch kim', 1000),   -- 4
    (N'Kim cương', 2000);   -- 5

-- ===== Người dùng: 15 nhân viên (1-15), 6 khách hàng (16-21)
INSERT INTO USERS (last_name, first_name, phone, email) VALUES
    (N'Nguyễn Văn', N'An', N'0901000001', N'an.nguyen@membau.vn'),   -- 1
    (N'Trần Thị', N'Bình', N'0901000002', N'binh.tran@membau.vn'),   -- 2
    (N'Lê Hoàng', N'Cường', N'0901000003', N'cuong.le@membau.vn'),   -- 3
    (N'Phạm Thị', N'Dung', N'0901000004', N'dung.pham@membau.vn'),   -- 4
    (N'Hoàng Văn', N'Em', N'0901000005', N'em.hoang@membau.vn'),   -- 5
    (N'Đỗ Thị', N'Giang', N'0901000006', N'giang.do@membau.vn'),   -- 6
    (N'Vũ Minh', N'Hải', N'0901000007', N'hai.vu@membau.vn'),   -- 7
    (N'Bùi Thị', N'Hoa', N'0901000008', N'hoa.bui@membau.vn'),   -- 8
    (N'Đặng Văn', N'Khánh', N'0901000009', N'khanh.dang@membau.vn'),   -- 9
    (N'Ngô Thị', N'Mai', N'0901000010', N'mai.ngo@membau.vn'),   -- 10
    (N'Phan Văn', N'Nam', N'0901000011', N'nam.phan@membau.vn'),   -- 11
    (N'Trịnh Thị', N'Oanh', N'0901000012', N'oanh.trinh@membau.vn'),   -- 12
    (N'Lý Văn', N'Phúc', N'0901000013', N'phuc.ly@membau.vn'),   -- 13
    (N'Mai Thị', N'Quỳnh', N'0901000014', N'quynh.mai@membau.vn'),   -- 14
    (N'Hồ Văn', N'Sơn', N'0901000015', N'son.ho@membau.vn'),   -- 15
    (N'Phạm Minh', N'Khoa', N'0912345601', N'khoa.pham@gmail.com'),   -- 16
    (N'Võ Thị', N'Lan', N'0912345602', N'lan.vo@gmail.com'),   -- 17
    (N'Đặng Quốc', N'Huy', N'0912345603', N'huy.dang@gmail.com'),   -- 18
    (N'Bùi Thu', N'Trang', N'0912345604', N'trang.bui@gmail.com'),   -- 19
    (N'Lý Gia', N'Bảo', N'0912345605', N'bao.ly@gmail.com'),   -- 20
    (N'Ngô Mỹ', N'Linh', N'09123456066', N'linh.ngo@gmail.com');   -- 21

-- ===== Chi nhánh (manager_id gán sau khi có nhân viên vì khóa ngoại vòng)
INSERT INTO BRANCH (name, building_number, street, city) VALUES
    (N'Membau Quận 1', N'45', N'Lê Lợi', N'TP. Hồ Chí Minh'),   -- 1
    (N'Membau Quận 3', N'120', N'Võ Văn Tần', N'TP. Hồ Chí Minh'),   -- 2
    (N'Membau Quận 7', N'15', N'Nguyễn Thị Thập', N'TP. Hồ Chí Minh'),   -- 3
    (N'Membau Hoàn Kiếm', N'8', N'Hàng Bài', N'Hà Nội'),   -- 4
    (N'Membau Hải Châu', N'72', N'Bạch Đằng', N'Đà Nẵng');   -- 5

-- ===== Nhân viên: quản lý trước, rồi nhân viên do quản lý giám sát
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

INSERT INTO EMPLOYEE_LANGUAGE (user_id, language) VALUES
    (1, N'Tiếng Việt'),
    (2, N'Tiếng Việt'),
    (3, N'Tiếng Việt'),
    (4, N'Tiếng Việt'),
    (5, N'Tiếng Việt'),
    (6, N'Tiếng Việt'),
    (7, N'Tiếng Việt'),
    (8, N'Tiếng Việt'),
    (9, N'Tiếng Việt'),
    (10, N'Tiếng Việt'),
    (11, N'Tiếng Việt'),
    (12, N'Tiếng Việt'),
    (13, N'Tiếng Việt'),
    (14, N'Tiếng Việt'),
    (15, N'Tiếng Việt'),
    (1, N'Tiếng Anh'),
    (2, N'Tiếng Anh'),
    (4, N'Tiếng Nhật'),
    (7, N'Tiếng Anh'),
    (10, N'Tiếng Anh'),
    (11, N'Tiếng Trung'),
    (13, N'Tiếng Hàn'),
    (14, N'Tiếng Anh');

-- ===== Khách hàng: điểm = tổng tiền các đơn Paid / 10.000, hạng theo điểm
INSERT INTO CUSTOMER (user_id, loyalty_points, rank_id) VALUES
    (16, 1421, 4),
    (17, 485, 2),
    (18, 466, 2),
    (19, 158, 1),
    (20, 86, 1),
    (21, 0, 1);

-- ===== Bàn ăn (bàn có phiên đang mở là 'Occupied')
INSERT INTO DINING_TABLE (name, status, qrcode, branch_id) VALUES
    (N'Bàn 01', N'Available', N'QR-CN1-B01', 1),   -- 1
    (N'Bàn 02', N'Occupied', N'QR-CN1-B02', 1),   -- 2
    (N'Bàn 03', N'Available', N'QR-CN1-B03', 1),   -- 3
    (N'Bàn 01', N'Available', N'QR-CN2-B01', 2),   -- 4
    (N'Bàn 02', N'Reserved', N'QR-CN2-B02', 2),   -- 5
    (N'Bàn 01', N'Available', N'QR-CN3-B01', 3),   -- 6
    (N'Bàn 02', N'Available', N'QR-CN3-B02', 3),   -- 7
    (N'Bàn 01', N'Occupied', N'QR-CN4-B01', 4),   -- 8
    (N'Bàn 02', N'Available', N'QR-CN4-B02', 4),   -- 9
    (N'Bàn 03', N'Available', N'QR-CN4-B03', 4),   -- 10
    (N'Bàn 01', N'Available', N'QR-CN5-B01', 5),   -- 11
    (N'Bàn 02', N'Maintenance', N'QR-CN5-B02', 5);   -- 12

INSERT INTO EMPLOYEE_TABLE (user_id, table_id) VALUES
    (2, 1),
    (2, 2),
    (2, 3),
    (5, 4),
    (5, 5),
    (8, 6),
    (8, 7),
    (11, 8),
    (11, 9),
    (12, 10),
    (14, 11),
    (14, 12);

-- ===== Ca làm việc và phân ca
INSERT INTO SHIFT (work_date, start_time, end_time, branch_id) VALUES
    (N'2026-12-03', N'09:00', N'15:00', 1),   -- 1
    (N'2026-12-03', N'15:00', N'22:00', 1),   -- 2
    (N'2026-12-04', N'09:00', N'15:00', 1),   -- 3
    (N'2026-12-04', N'15:00', N'22:00', 1),   -- 4
    (N'2026-12-03', N'09:00', N'15:00', 2),   -- 5
    (N'2026-12-03', N'15:00', N'22:00', 2),   -- 6
    (N'2026-12-04', N'09:00', N'15:00', 2),   -- 7
    (N'2026-12-04', N'15:00', N'22:00', 2),   -- 8
    (N'2026-12-03', N'09:00', N'15:00', 3),   -- 9
    (N'2026-12-03', N'15:00', N'22:00', 3),   -- 10
    (N'2026-12-04', N'09:00', N'15:00', 3),   -- 11
    (N'2026-12-04', N'15:00', N'22:00', 3),   -- 12
    (N'2026-12-03', N'09:00', N'15:00', 4),   -- 13
    (N'2026-12-03', N'15:00', N'22:00', 4),   -- 14
    (N'2026-12-04', N'09:00', N'15:00', 4),   -- 15
    (N'2026-12-04', N'15:00', N'22:00', 4),   -- 16
    (N'2026-12-03', N'09:00', N'15:00', 5),   -- 17
    (N'2026-12-03', N'15:00', N'22:00', 5),   -- 18
    (N'2026-12-04', N'09:00', N'15:00', 5),   -- 19
    (N'2026-12-04', N'15:00', N'22:00', 5);   -- 20

INSERT INTO EMPLOYEE_SHIFT (user_id, shift_id) VALUES
    (1, 1),
    (2, 1),
    (3, 1),
    (2, 2),
    (3, 2),
    (1, 3),
    (2, 3),
    (3, 3),
    (2, 4),
    (3, 4),
    (4, 5),
    (5, 5),
    (5, 6),
    (4, 7),
    (5, 7),
    (5, 8),
    (7, 9),
    (8, 9),
    (9, 9),
    (8, 10),
    (9, 10),
    (7, 11),
    (8, 11),
    (9, 11),
    (8, 12),
    (9, 12),
    (10, 13),
    (11, 13),
    (12, 13),
    (11, 14),
    (12, 14),
    (10, 15),
    (11, 15),
    (12, 15),
    (11, 16),
    (12, 16),
    (13, 17),
    (14, 17),
    (15, 17),
    (14, 18),
    (15, 18),
    (13, 19),
    (14, 19),
    (15, 19),
    (14, 20),
    (15, 20);

-- ===== Danh mục (cha trước, con sau), sản phẩm, tồn kho
INSERT INTO CATEGORY (name, is_available, parent_id) VALUES
    (N'Món chính', 1, NULL),   -- 1
    (N'Lẩu', 1, 1),   -- 2
    (N'Món nhúng lẩu', 1, 1),   -- 3
    (N'Đồ uống', 1, NULL),   -- 4
    (N'Tráng miệng', 1, NULL),   -- 5
    (N'Món theo mùa', 0, NULL);   -- 6

INSERT INTO PRODUCT (name, base_price, image) VALUES
    (N'Lẩu Thái Tomyum', 329000, N'images/lau-thai-tomyum.jpg'),   -- 1
    (N'Lẩu nấm thiên nhiên', 289000, N'images/lau-nam.jpg'),   -- 2
    (N'Lẩu bò Wagyu', 459000, N'images/lau-bo-wagyu.jpg'),   -- 3
    (N'Bò Mỹ thái lát', 159000, N'images/bo-my.jpg'),   -- 4
    (N'Tôm sú tươi', 139000, N'images/tom-su.jpg'),   -- 5
    (N'Viên thả lẩu thập cẩm', 89000, N'images/vien-tha-lau.jpg'),   -- 6
    (N'Rau nấm tổng hợp', 69000, N'images/rau-nam.jpg'),   -- 7
    (N'Trà đào cam sả', 45000, N'images/tra-dao.jpg'),   -- 8
    (N'Nước ép dưa hấu', 39000, N'images/ep-dua-hau.jpg'),   -- 9
    (N'Bia Tiger lon', 32000, N'images/bia-tiger.jpg'),   -- 10
    (N'Kem trà xanh', 35000, N'images/kem-tra-xanh.jpg'),   -- 11
    (N'Chè khúc bạch', 39000, N'images/che-khuc-bach.jpg'),   -- 12
    (N'Lẩu cua đồng mùa thu', 349000, N'images/lau-cua-dong.jpg');   -- 13

INSERT INTO CATEGORY_PRODUCT (category_id, product_id) VALUES
    (2, 1),
    (2, 2),
    (2, 3),
    (3, 4),
    (1, 4),
    (3, 5),
    (3, 6),
    (3, 7),
    (4, 8),
    (4, 9),
    (4, 10),
    (5, 11),
    (5, 12),
    (6, 13);

INSERT INTO BRANCH_PRODUCT (branch_id, product_id, stock_available) VALUES
    (1, 1, 80),
    (1, 2, 93),
    (1, 3, 15),
    (1, 4, 119),
    (1, 5, 132),
    (1, 6, 145),
    (1, 7, 68),
    (1, 8, 81),
    (1, 9, 94),
    (1, 10, 107),
    (1, 11, 120),
    (1, 12, 133),
    (1, 13, 20),
    (2, 1, 87),
    (2, 2, 100),
    (2, 4, 126),
    (2, 5, 139),
    (2, 6, 62),
    (2, 7, 75),
    (2, 8, 88),
    (2, 9, 101),
    (2, 10, 0),
    (2, 11, 127),
    (2, 12, 140),
    (3, 1, 94),
    (3, 2, 107),
    (3, 4, 133),
    (3, 5, 146),
    (3, 6, 69),
    (3, 7, 82),
    (3, 8, 95),
    (3, 9, 108),
    (3, 10, 121),
    (3, 11, 134),
    (3, 12, 147),
    (4, 1, 101),
    (4, 2, 114),
    (4, 3, 10),
    (4, 4, 140),
    (4, 5, 63),
    (4, 6, 76),
    (4, 7, 89),
    (4, 8, 102),
    (4, 9, 115),
    (4, 10, 128),
    (4, 11, 141),
    (4, 12, 64),
    (5, 1, 108),
    (5, 2, 121),
    (5, 4, 147),
    (5, 5, 70),
    (5, 6, 83),
    (5, 7, 96),
    (5, 8, 109),
    (5, 9, 122),
    (5, 10, 135),
    (5, 11, 148),
    (5, 12, 71);

INSERT INTO PRODUCT_OPTION (name) VALUES
    (N'Mức cay'),   -- 1
    (N'Kích cỡ nồi lẩu'),   -- 2
    (N'Lượng đá'),   -- 3
    (N'Lượng đường'),   -- 4
    (N'Nước chấm');   -- 5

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
    (1, 1),
    (1, 2),
    (2, 1),
    (2, 2),
    (3, 1),
    (3, 2),
    (13, 1),
    (13, 2),
    (4, 5),
    (5, 5),
    (8, 3),
    (8, 4),
    (9, 3),
    (9, 4),
    (10, 3);

-- ===== Khuyến mãi
INSERT INTO PROMOTION (name, condition, start_date, end_date) VALUES
    (N'Chào tháng 10', N'Áp dụng cho hóa đơn từ 500.000đ', N'2026-10-01', N'2026-10-31'),   -- 1
    (N'Black Friday', N'Áp dụng cho mọi hóa đơn', N'2026-11-20', N'2026-11-30'),   -- 2
    (N'Khai trương Quận 7', N'Chỉ áp dụng tại chi nhánh Quận 7', N'2026-11-01', N'2026-12-31'),   -- 3
    (N'Ưu đãi hội viên Vàng', N'Dành cho khách hạng Vàng trở lên', N'2026-11-01', N'2027-01-31'),   -- 4
    (N'Mùa lễ hội cuối năm', N'Giảm 10% (tối đa 100.000đ) và cộng 20 điểm', N'2026-12-01', N'2026-12-31'),   -- 5
    (N'Tết Dương lịch 2027', N'Tặng điểm thưởng, không giảm tiền', N'2027-01-01', N'2027-01-05');   -- 6

INSERT INTO PROMOTION_BRANCH (promotion_id, branch_id) VALUES
    (1, 1),
    (1, 2),
    (1, 3),
    (1, 4),
    (1, 5),
    (2, 1),
    (2, 2),
    (2, 3),
    (2, 4),
    (2, 5),
    (3, 3),
    (4, 1),
    (4, 2),
    (4, 3),
    (4, 4),
    (4, 5),
    (5, 1),
    (5, 2),
    (5, 4),
    (5, 5),
    (6, 1),
    (6, 2),
    (6, 3),
    (6, 4),
    (6, 5);

INSERT INTO PROMOTION_RANK (promotion_id, rank_id, discount_percent, max_discount, bonus_points) VALUES
    (1, 1, 5, 50000, 0),
    (1, 2, 5, 50000, 0),
    (1, 3, 7, 80000, 0),
    (1, 4, 10, 100000, 0),
    (1, 5, 12, 150000, 0),
    (2, 1, 10, 100000, 0),
    (2, 2, 10, 100000, 0),
    (2, 3, 12, 150000, 0),
    (2, 4, 15, 200000, 0),
    (2, 5, 20, 300000, 0),
    (3, 1, 20, 200000, 0),
    (3, 2, 20, 200000, 0),
    (3, 3, 20, 200000, 0),
    (3, 4, 20, 200000, 0),
    (3, 5, 20, 200000, 0),
    (4, 3, 15, 300000, 50),
    (4, 4, 18, 300000, 50),
    (4, 5, 20, 300000, 50),
    (5, 1, 10, 100000, 20),
    (5, 2, 10, 100000, 20),
    (5, 3, 10, 100000, 20),
    (5, 4, 10, 100000, 20),
    (5, 5, 10, 100000, 20),
    (6, 1, 0, 0, 100),
    (6, 2, 0, 0, 100),
    (6, 3, 0, 0, 100),
    (6, 4, 0, 0, 100),
    (6, 5, 0, 0, 100);

-- ===== Phiên ăn (phiên 14, 15 đang mở)
INSERT INTO DINING_SESSION (status, table_id, customer_id) VALUES
    (N'Completed', 1, 16),   -- 1: bàn 1 (chi nhánh 1)
    (N'Completed', 4, 17),   -- 2: bàn 4 (chi nhánh 2)
    (N'Completed', 8, NULL),   -- 3: bàn 8 (chi nhánh 4)
    (N'Completed', 11, 19),   -- 4: bàn 11 (chi nhánh 5)
    (N'Completed', 6, 18),   -- 5: bàn 6 (chi nhánh 3)
    (N'Completed', 2, 16),   -- 6: bàn 2 (chi nhánh 1)
    (N'Completed', 9, 20),   -- 7: bàn 9 (chi nhánh 4)
    (N'Completed', 5, 17),   -- 8: bàn 5 (chi nhánh 2)
    (N'Completed', 1, 16),   -- 9: bàn 1 (chi nhánh 1)
    (N'Cancelled', 11, 21),   -- 10: bàn 11 (chi nhánh 5)
    (N'Completed', 7, 18),   -- 11: bàn 7 (chi nhánh 3)
    (N'Completed', 3, 19),   -- 12: bàn 3 (chi nhánh 1)
    (N'Completed', 10, NULL),   -- 13: bàn 10 (chi nhánh 4)
    (N'Active', 2, 16),   -- 14: bàn 2 (chi nhánh 1)
    (N'Active', 8, 20);   -- 15: bàn 8 (chi nhánh 4)

-- ===== Đơn hàng: total_amount = tổng (quantity * price_at_time) các món của đơn
INSERT INTO ORDERS (status, created_at, session_id, promotion_id, total_amount) VALUES
    (N'Paid', N'2026-10-05 12:10', 1, 1, 4490000),   -- 1
    (N'Paid', N'2026-10-12 18:30', 2, 1, 2081000),   -- 2
    (N'Paid', N'2026-10-18 19:05', 3, NULL, 953000),   -- 3
    (N'Paid', N'2026-10-25 12:40', 4, NULL, 804000),   -- 4
    (N'Paid', N'2026-11-02 18:15', 5, 3, 2738000),   -- 5
    (N'Paid', N'2026-11-08 19:00', 6, NULL, 2955000),   -- 6
    (N'Paid', N'2026-11-08 20:10', 6, NULL, 1137000),   -- 7
    (N'Paid', N'2026-11-15 18:45', 7, NULL, 863000),   -- 8
    (N'Paid', N'2026-11-22 19:20', 8, 2, 2772000),   -- 9
    (N'Paid', N'2026-11-25 18:00', 9, 2, 5633000),   -- 10
    (N'Cancelled', N'2026-11-25 19:30', 9, NULL, 156000),   -- 11
    (N'Cancelled', N'2026-11-28 12:00', 10, NULL, 419000),   -- 12
    (N'Paid', N'2026-11-29 19:10', 11, 3, 1925000),   -- 13
    (N'Paid', N'2026-12-01 18:30', 12, 5, 782000),   -- 14
    (N'Paid', N'2026-12-02 12:15', 13, NULL, 714000),   -- 15
    (N'Pending', N'2026-12-03 06:00', 14, NULL, 867000),   -- 16
    (N'Pending', N'2026-12-03 06:00', 15, NULL, 476000);   -- 17

INSERT INTO ORDER_DETAIL (order_id, orderdetail_id, quantity, price_at_time, product_id) VALUES
    (1, 1, 3, 329000, 1),
    (1, 2, 8, 159000, 4),
    (1, 3, 6, 139000, 5),
    (1, 4, 4, 89000, 6),
    (1, 5, 3, 69000, 7),
    (1, 6, 10, 45000, 8),
    (1, 7, 12, 32000, 10),
    (2, 1, 2, 289000, 2),
    (2, 2, 4, 159000, 4),
    (2, 3, 3, 139000, 5),
    (2, 4, 2, 69000, 7),
    (2, 5, 4, 39000, 9),
    (2, 6, 4, 39000, 12),
    (3, 1, 1, 329000, 1),
    (3, 2, 2, 159000, 4),
    (3, 3, 2, 89000, 6),
    (3, 4, 4, 32000, 10),
    (4, 1, 1, 289000, 2),
    (4, 2, 2, 139000, 5),
    (4, 3, 1, 69000, 7),
    (4, 4, 2, 45000, 8),
    (4, 5, 2, 39000, 12),
    (5, 1, 2, 329000, 1),
    (5, 2, 5, 159000, 4),
    (5, 3, 4, 139000, 5),
    (5, 4, 3, 89000, 6),
    (5, 5, 6, 45000, 8),
    (5, 6, 6, 32000, 10),
    (6, 1, 2, 459000, 3),
    (6, 2, 6, 159000, 4),
    (6, 3, 4, 139000, 5),
    (6, 4, 3, 69000, 7),
    (6, 5, 10, 32000, 10),
    (7, 1, 4, 159000, 4),
    (7, 2, 3, 89000, 6),
    (7, 3, 6, 39000, 12),
    (8, 1, 1, 289000, 2),
    (8, 2, 2, 159000, 4),
    (8, 3, 2, 89000, 6),
    (8, 4, 2, 39000, 9),
    (9, 1, 2, 329000, 1),
    (9, 2, 6, 159000, 4),
    (9, 3, 4, 139000, 5),
    (9, 4, 2, 89000, 6),
    (9, 5, 6, 45000, 8),
    (9, 6, 4, 39000, 12),
    (10, 1, 3, 459000, 3),
    (10, 2, 10, 159000, 4),
    (10, 3, 8, 139000, 5),
    (10, 4, 6, 89000, 6),
    (10, 5, 4, 69000, 7),
    (10, 6, 8, 45000, 8),
    (10, 7, 12, 32000, 10),
    (11, 1, 4, 39000, 12),
    (12, 1, 1, 329000, 1),
    (12, 2, 2, 45000, 8),
    (13, 1, 2, 289000, 2),
    (13, 2, 4, 159000, 4),
    (13, 3, 3, 139000, 5),
    (13, 4, 2, 69000, 7),
    (13, 5, 4, 39000, 9),
    (14, 1, 1, 329000, 1),
    (14, 2, 2, 159000, 4),
    (14, 3, 3, 45000, 8),
    (15, 1, 1, 289000, 2),
    (15, 2, 2, 139000, 5),
    (15, 3, 1, 69000, 7),
    (15, 4, 2, 39000, 9),
    (16, 1, 1, 459000, 3),
    (16, 2, 2, 159000, 4),
    (16, 3, 2, 45000, 8),
    (17, 1, 1, 329000, 1),
    (17, 2, 1, 69000, 7),
    (17, 3, 2, 39000, 9);

INSERT INTO ORDER_DETAIL_VARIANT (order_id, orderdetail_id, product_option_id, product_variant_id) VALUES
    (1, 1, 1, 1),
    (1, 1, 2, 2),
    (1, 2, 5, 3),
    (1, 3, 5, 1),
    (1, 6, 3, 2),
    (1, 6, 4, 3),
    (1, 7, 3, 3),
    (2, 1, 1, 2),
    (2, 1, 2, 3),
    (2, 2, 5, 1),
    (2, 3, 5, 2),
    (2, 5, 3, 2),
    (2, 5, 4, 3),
    (3, 1, 1, 3),
    (3, 1, 2, 1),
    (3, 2, 5, 2),
    (3, 4, 3, 2),
    (4, 1, 1, 1),
    (4, 1, 2, 2),
    (4, 2, 5, 3),
    (4, 4, 3, 3),
    (4, 4, 4, 1),
    (5, 1, 1, 2),
    (5, 1, 2, 3),
    (5, 2, 5, 1),
    (5, 3, 5, 2),
    (5, 5, 3, 2),
    (5, 5, 4, 3),
    (5, 6, 3, 3),
    (6, 1, 1, 3),
    (6, 1, 2, 1),
    (6, 2, 5, 2),
    (6, 3, 5, 3),
    (6, 5, 3, 3),
    (7, 1, 5, 2),
    (8, 1, 1, 2),
    (8, 1, 2, 3),
    (8, 2, 5, 1),
    (8, 4, 3, 1),
    (8, 4, 4, 2),
    (9, 1, 1, 3),
    (9, 1, 2, 1),
    (9, 2, 5, 2),
    (9, 3, 5, 3),
    (9, 5, 3, 3),
    (9, 5, 4, 1),
    (10, 1, 1, 1),
    (10, 1, 2, 2),
    (10, 2, 5, 3),
    (10, 3, 5, 1),
    (10, 6, 3, 2),
    (10, 6, 4, 3),
    (10, 7, 3, 3),
    (12, 1, 1, 3),
    (12, 1, 2, 1),
    (12, 2, 3, 3),
    (12, 2, 4, 1),
    (13, 1, 1, 1),
    (13, 1, 2, 2),
    (13, 2, 5, 3),
    (13, 3, 5, 1),
    (13, 5, 3, 1),
    (13, 5, 4, 2),
    (14, 1, 1, 2),
    (14, 1, 2, 3),
    (14, 2, 5, 1),
    (14, 3, 3, 3),
    (14, 3, 4, 1),
    (15, 1, 1, 3),
    (15, 1, 2, 1),
    (15, 2, 5, 2),
    (15, 4, 3, 2),
    (15, 4, 4, 3),
    (16, 1, 1, 1),
    (16, 1, 2, 2),
    (16, 2, 5, 3),
    (16, 3, 3, 2),
    (16, 3, 4, 3),
    (17, 1, 1, 2),
    (17, 1, 2, 3),
    (17, 3, 3, 3),
    (17, 3, 4, 1);

GO

/* =====================================================================
   KỊCH BẢN DEMO CÓ SẴN TRONG DỮ LIỆU
   - Khách 16 Phạm Minh Khoa: 1421 điểm, hạng Bạch kim, còn thiếu 579 điểm lên Kim cương
   - Khách 17 Võ Thị Lan: 485 điểm, hạng Bạc, còn thiếu 15 điểm lên Vàng
   - Khách 18 Đặng Quốc Huy: 466 điểm, hạng Bạc, còn thiếu 34 điểm lên Vàng
   - Khách 19 Bùi Thu Trang: 158 điểm, hạng Thành viên, còn thiếu 42 điểm lên Bạc
   - Khách 20 Lý Gia Bảo: 86 điểm, hạng Thành viên, còn thiếu 114 điểm lên Bạc
   - Khách 21 Ngô Mỹ Linh: 0 điểm, hạng Thành viên, còn thiếu 200 điểm lên Bạc
   - 2.1 Xóa món: món 11 (Kem trà xanh) chưa ai đặt -> xóa cứng;
         món 1 (Lẩu Thái) đã có trong đơn Paid -> xóa mềm;
         món 3 (Lẩu bò Wagyu) đang trong đơn Pending của phiên 14 -> không cho xóa.
   - 2.2.1 CTKM: 1 và 2 đã hết hạn; 3 chỉ áp dụng chi nhánh 3 (Quận 7);
         4 chỉ dành cho hạng Vàng trở lên; 6 chưa bắt đầu (từ 01/01/2027).
   - 2.2.2: phiên 14, 15 đang mở, có đơn Pending để thêm/xóa món và chuyển 'Paid'.
   - 2.3.1: Lẩu bò Wagyu chỉ bán ở chi nhánh 1, 4; Bia Tiger hết hàng ở chi nhánh 2;
         Lẩu cua đồng thuộc danh mục 'Món theo mùa' đang tạm ngưng.
   - 2.3.2: đơn Paid trải từ 10/2026 đến 12/2026, ở 5 chi nhánh, 3 thành phố.
   - 2.4a (tiền giảm theo hạng hiện tại của khách):
         đơn 1: tổng 4,490,000đ, CTKM 1, 10% = 449,000đ -> bị chặn ở mức tối đa 100,000đ, kết quả 100,000đ
         đơn 2: tổng 2,081,000đ, CTKM 1, 5% = 104,050đ -> bị chặn ở mức tối đa 50,000đ, kết quả 50,000đ
         đơn 5: tổng 2,738,000đ, CTKM 3, 20% = 547,600đ -> bị chặn ở mức tối đa 200,000đ, kết quả 200,000đ
         đơn 9: tổng 2,772,000đ, CTKM 2, 10% = 277,200đ -> bị chặn ở mức tối đa 100,000đ, kết quả 100,000đ
         đơn 10: tổng 5,633,000đ, CTKM 2, 15% = 844,950đ -> bị chặn ở mức tối đa 200,000đ, kết quả 200,000đ
         đơn 13: tổng 1,925,000đ, CTKM 3, 20% = 385,000đ -> bị chặn ở mức tối đa 200,000đ, kết quả 200,000đ
         đơn 14: tổng 782,000đ, CTKM 5, 10% = 78,200đ -> giảm bình thường, kết quả 78,200đ
         đơn 3 không có CTKM -> 0; mã đơn 999 không tồn tại -> -1.
   ===================================================================== */
