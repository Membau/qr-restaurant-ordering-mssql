SELECT
    dbo.fn_CalcOrderDiscount(14)   AS Don14_GiamBinhThuong,
    dbo.fn_CalcOrderDiscount(1)    AS Don1_BiChanMax,
    dbo.fn_CalcOrderDiscount(3)    AS Don3_KhongCTKM,
    dbo.fn_CalcOrderDiscount(999)  AS Don999_KhongTonTai,
    dbo.fn_CalcOrderDiscount(NULL) AS DonNull_ThamSoLoi;

SELECT o.order_id, o.total_amount, o.promotion_id,
    dbo.fn_CalcOrderDiscount(o.order_id) AS discount_amount
FROM dbo.ORDERS o WHERE o.promotion_id IS NOT NULL ORDER BY o.order_id;
GO