@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"
set "PYTHONUNBUFFERED=1"
set "PYTHONIOENCODING=utf-8"

set "PORT=8000"
if not "%~1"=="" set "PORT=%~1"

if not exist ".venv\Scripts\python.exe" (
    echo [LOI] Khong tim thay .venv\Scripts\python.exe
    echo       Hay tao virtual environment va cai thu vien theo huong dan trong README.md.
    pause
    exit /b 1
)

echo ========================================================
echo   Khoi dong MemBau Django Web Server (Port %PORT%)
echo ========================================================
echo   - Dang nhap        : http://127.0.0.1:%PORT%/login/
echo   - Tenant Admin     : http://127.0.0.1:%PORT%/tenant-admin/
echo   - MS SQL Portal    : http://127.0.0.1:%PORT%/sql/
echo   - Trang QR Khach   : http://127.0.0.1:%PORT%/sql/qr/?qrcode=QR-CN1-B01
echo ========================================================
echo   Nhan Ctrl + C de dung server.
echo.

".venv\Scripts\python.exe" manage.py runserver 127.0.0.1:%PORT%
if errorlevel 1 (
    echo.
    echo [LOI] Django server bi dung dot ngot ^(ma loi %ERRORLEVEL%^).
    pause
    exit /b 1
)
exit /b 0
