@echo off
cd /d "%~dp0"
python -c "import fastapi,uvicorn" >nul 2>&1
if errorlevel 1 (
    echo First install Python 3.12 and run: python -m pip install -r requirements.txt
    pause
    exit /b 1
)
python local_start.py
pause
