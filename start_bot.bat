@echo off
chcp 65001 >nul
title Account Market Bot
cd /d "%~dp0"
color 0A
setlocal EnableExtensions EnableDelayedExpansion

echo ========================================
echo   Account Market Bot
echo ========================================
echo.

where python >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python not found in PATH
    echo Install Python 3.12 and enable "Add python.exe to PATH".
    pause
    exit /b 1
)

for /f "tokens=2 delims= " %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo Found: Python !PYVER!

echo !PYVER! | findstr /R "^3\.1[4-9] ^3\.[2-9][0-9] ^[4-9]" >nul
if not errorlevel 1 (
    echo [ERROR] Python !PYVER! is too new. Use Python 3.10 - 3.13.
    pause
    exit /b 1
)

if exist "venv\Scripts\python.exe" (
    venv\Scripts\python.exe -c "import sys; exit(0 if sys.version_info < (3,14) else 1)" 2>nul
    if errorlevel 1 (
        echo Old venv uses incompatible Python - deleting...
        rmdir /s /q venv
    )
)

if not exist "venv\Scripts\python.exe" (
    echo Creating virtual environment...
    python -m venv venv
    if errorlevel 1 (
        echo [ERROR] Failed to create venv.
        pause
        exit /b 1
    )
)

call venv\Scripts\activate.bat

echo Installing packages...
python -m pip install --upgrade pip
if errorlevel 1 goto :install_error
python -m pip install -r requirements.txt
if errorlevel 1 goto :install_error

echo [OK] Packages ready
echo.

REM Read .env if it exists; ask again if BOT_TOKEN is missing/empty.
if exist ".env" (
    for /f "usebackq tokens=1,* delims==" %%A in (".env") do (
        if /i "%%A"=="BOT_TOKEN" set "BOT_TOKEN=%%B"
        if /i "%%A"=="ADMIN_IDS" set "ADMIN_ID=%%B"
        if /i "%%A"=="XROCKET_TOKEN" set "XROCKET_TOKEN=%%B"
        if /i "%%A"=="CRYPTOBOT_TOKEN" set "CRYPTOBOT_TOKEN=%%B"
        if /i "%%A"=="REFERRAL_PERCENT" set "REFERRAL_PERCENT=%%B"
    )
)

if not defined BOT_TOKEN (
    echo ========== FIRST SETUP ==========
    set /p "BOT_TOKEN=BOT TOKEN from @BotFather: "
)
if not defined BOT_TOKEN (
    echo [ERROR] Token is empty. Nothing was saved.
    pause
    exit /b 1
)

if not defined ADMIN_ID (
    set /p "ADMIN_ID=Your Telegram ID from @userinfobot (or Enter): "
)
if not defined ADMIN_ID set "ADMIN_ID=0"

(
    echo BOT_TOKEN=!BOT_TOKEN!
    echo ADMIN_IDS=!ADMIN_ID!
    if not defined REFERRAL_PERCENT set "REFERRAL_PERCENT=10"
    echo REFERRAL_PERCENT=!REFERRAL_PERCENT!
    if defined XROCKET_TOKEN echo XROCKET_TOKEN=!XROCKET_TOKEN!
    if defined CRYPTOBOT_TOKEN echo CRYPTOBOT_TOKEN=!CRYPTOBOT_TOKEN!
) > ".env"

echo [OK] .env saved.
echo.
echo Starting bot...
echo ========================================
python main.py
echo.
pause
exit /b

:install_error
echo.
echo [ERROR] Package installation failed.
echo Check your internet connection and Python version.
pause
exit /b 1
