@echo off
setlocal
cd /d "%~dp0"
set "STYLE_PYTHON=%~dp0.runtime\Scripts\python.exe"
if exist "%STYLE_PYTHON%" goto check
set "STYLE_PYTHON=%~dp0..\.runtime\Scripts\python.exe"
if exist "%STYLE_PYTHON%" goto check
set "STYLE_PYTHON=%~dp0.runtime\Scripts\python.exe"
python -m venv "%~dp0.runtime"
if errorlevel 1 goto failed
:check
"%STYLE_PYTHON%" -c "from PySide6.QtWidgets import QApplication" >nul 2>&1
if not errorlevel 1 goto run
"%STYLE_PYTHON%" -m ensurepip --upgrade
"%STYLE_PYTHON%" -m pip install -r "%~dp0requirements.txt"
if errorlevel 1 goto failed
:run
if "%~1"=="--check" (
  "%STYLE_PYTHON%" -c "import PySide6; print('StyleMatch AI ready')"
  exit /b
)
"%STYLE_PYTHON%" "%~dp0main.py"
if errorlevel 1 pause
exit /b
:failed
echo Install Python 3.11 or newer with Add Python to PATH enabled.
echo Then open this file again. Internet is needed for first-time setup.
pause
exit /b 1
