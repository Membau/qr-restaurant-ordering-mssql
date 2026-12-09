@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

set "NO_PAUSE=0"
if /I "%~1"=="--no-pause" set "NO_PAUSE=1"

echo ========================================================
echo   Kiem tra ^& Khoi dong MS SQL Server (MSSQLSERVER)
echo ========================================================

set "SQL_STATUS=NOT_FOUND"
for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "$s = Get-Service -Name 'MSSQLSERVER' -ErrorAction SilentlyContinue; if ($s) { $s.Status } else { 'NOT_FOUND' }"`) do set "SQL_STATUS=%%S"

if /I "%SQL_STATUS%"=="NOT_FOUND" (
    echo [LOI] Khong tim thay dich vu SQL Server ^(MSSQLSERVER^) tren may nay.
    if "%NO_PAUSE%"=="0" pause
    exit /b 1
)

if /I "%SQL_STATUS%"=="Running" (
    echo [OK] SQL Server ^(MSSQLSERVER^) dang chay.
) else (
    echo [..] SQL Server dang o trang thai: %SQL_STATUS%. Dang khoi dong...
    net start MSSQLSERVER >nul 2>&1
    if errorlevel 1 (
        echo [..] Can quyen Administrator de bat dich vu MSSQLSERVER. Vui long xac nhan UAC...
        powershell -NoProfile -Command "Start-Process powershell -Verb RunAs -Wait -ArgumentList '-NoProfile -Command Start-Service MSSQLSERVER'"
    )
    set "SQL_STATUS=STOPPED"
    for /f "usebackq delims=" %%S in (`powershell -NoProfile -Command "$s = Get-Service -Name 'MSSQLSERVER' -ErrorAction SilentlyContinue; if ($s) { $s.Status } else { 'NOT_FOUND' }"`) do set "SQL_STATUS=%%S"
    if /I not "%SQL_STATUS%"=="Running" (
        echo [LOI] Khong the khoi dong SQL Server ^(trang thai hien tai: %SQL_STATUS%^).
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )
    echo [OK] Da khoi dong SQL Server ^(MSSQLSERVER^) thanh cong.
)

if exist ".venv\Scripts\python.exe" (
    echo [..] Dang kiem tra ket noi CSDL RestaurantChainDB...
    ".venv\Scripts\python.exe" -c "import os, django; os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings'); django.setup(); from apps.sqlserver.db import query_scalar; print('[OK] Ket noi thanh cong toi CSDL:', query_scalar('SELECT DB_NAME()'))"
    if errorlevel 1 (
        echo [LOI] Khong ket noi duoc toi CSDL RestaurantChainDB.
        echo       Kiem tra lai file .env hoac chay: .venv\Scripts\python.exe scripts\init_btl2_db.py
        if "%NO_PAUSE%"=="0" pause
        exit /b 1
    )
) else (
    echo [CANH BAO] Khong tim thay .venv\Scripts\python.exe nen bo qua buoc kiem tra ket noi DB.
)

if "%NO_PAUSE%"=="0" pause
exit /b 0
