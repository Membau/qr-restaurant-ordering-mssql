-- Kiểm thử R2 (Hợp lệ, INSERT sai, UPDATE sai, INSERT đa dòng, dọn dữ liệu)
INSERT INTO EMPLOYEE_TABLE (user_id, table_id) VALUES (6, 4);
GO
INSERT INTO EMPLOYEE_TABLE (user_id, table_id) VALUES (2, 4);
GO
UPDATE EMPLOYEE_TABLE SET table_id = 6 WHERE user_id = 6 AND table_id = 4;
GO
INSERT INTO EMPLOYEE_TABLE (user_id, table_id) VALUES (3, 1), (2, 8);
GO
DELETE FROM EMPLOYEE_TABLE WHERE user_id = 6 AND table_id = 4;
GO

-- Kiểm thử R6 (Hợp lệ, INSERT sai, UPDATE sai, INSERT đa dòng, dọn dữ liệu)
INSERT INTO EMPLOYEE_SHIFT (user_id, shift_id) VALUES (6, 3);
GO
INSERT INTO EMPLOYEE_SHIFT (user_id, shift_id) VALUES (2, 3);
GO
UPDATE EMPLOYEE_SHIFT SET shift_id = 1 WHERE user_id = 6 AND shift_id = 3;
GO
INSERT INTO EMPLOYEE_SHIFT (user_id, shift_id) VALUES (6, 4), (2, 5);
GO
DELETE FROM EMPLOYEE_SHIFT WHERE user_id = 6 AND shift_id = 3;
GO