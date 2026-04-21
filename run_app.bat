@echo off
:: ============================================================
:: Crop Monitoring System — Launch Dashboard
:: ============================================================

title Crop Monitor Dashboard

echo.
echo  Starting Crop Monitoring Dashboard...
echo  Field: Chak 7-11/L, Lahorianwala, Sahiwal
echo.

:: Activate virtual environment if it exists
IF EXIST venv\Scripts\activate.bat (
    call venv\Scripts\activate.bat
)

:: Launch Streamlit
streamlit run app.py

pause
