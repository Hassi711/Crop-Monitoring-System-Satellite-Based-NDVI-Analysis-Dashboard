@echo off
:: ============================================================
:: Crop Monitoring System — Windows Setup Script
:: Run this ONCE to set up the environment
:: ============================================================

title Crop Monitor Setup

echo.
echo  ============================================
echo    Crop Monitoring System — SETUP
echo    Field: Chak 7-11/L, Sahiwal, Pakistan
echo  ============================================
echo.

:: Check Python is available
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python not found. Please install Python 3.9+ from https://python.org
    pause
    exit /b 1
)

echo [1/4] Python found. Creating virtual environment...
python -m venv venv

echo [2/4] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3/4] Installing required libraries...
pip install --upgrade pip
pip install -r requirements.txt

echo.
echo [4/4] Setting up Google Earth Engine authentication...
echo.
echo  IMPORTANT: A browser window will open.
echo  Sign in with your Google account and approve access.
echo  Come back here once done.
echo.
pause

earthengine authenticate

echo.
echo  ============================================
echo   Setup Complete!
echo  ============================================
echo.
echo  To run the dashboard:
echo    1. Double-click  run_app.bat
echo    OR
echo    2. In terminal:  streamlit run app.py
echo.
pause
