@echo off
setlocal
cd /d "%~dp0"
title ERM Secured Business Records

echo ==============================================
echo   ERM - Secured Business Records
 echo  First run may take a few minutes to install dependencies.
echo ==============================================
echo.

where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py -3"
) else (
  where python >nul 2>nul
  if %errorlevel%==0 (
    set "PY=python"
  ) else (
    echo ERROR: Python 3 was not found.
    echo Install Python 3.10 or newer from https://www.python.org/downloads/
    echo During installation, tick Add Python to PATH, then reopen this file.
    pause
    exit /b 1
  )
)

set "VENV=.venv_erm"

if not exist "%VENV%\Scripts\python.exe" (
  echo Creating a fresh virtual environment...
  %PY% -m venv "%VENV%"
  if errorlevel 1 (
    echo ERROR: Could not create the virtual environment.
    echo Check that Python 3 is installed correctly.
    pause
    exit /b 1
  )
)

echo Installing required packages if needed...
%VENV%\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 (
  echo ERROR: Package installation failed. Check your internet connection and try again.
  pause
  exit /b 1
)

echo.
echo Starting ERM. Keep this window open while using the app.
start "" http://127.0.0.1:5000
%VENV%\Scripts\python.exe app.py
pause
