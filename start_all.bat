@echo off
setlocal EnableExtensions
chcp 65001 >nul
cd /d "%~dp0"

echo [1/2] Khoi dong ^& kiem tra MS SQL Server...
call "%~dp0start_mssql.bat" --no-pause
if errorlevel 1 (
    echo [LOI] Khong the khoi dong SQL Server. Dung khoi dong web.
    pause
    exit /b 1
)

echo.
echo [2/2] Khoi dong Django Web Server...
call "%~dp0start_web.bat" %~1
exit /b %ERRORLEVEL%
