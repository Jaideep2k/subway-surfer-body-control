@echo off
title Subway Surfer Body Control
cd /d "%~dp0"

echo.
echo  ===========================================
echo    SUBWAY SURFER BODY CONTROL
echo  ===========================================
echo.

REM ---------- 1. find Python ----------
set "PY="
where py >nul 2>&1
if %errorlevel%==0 set "PY=py -3"
if defined PY goto havepy
where python >nul 2>&1
if %errorlevel%==0 set "PY=python"
:havepy
if not defined PY goto nopython

REM ---------- 2. one-time setup ----------
if not exist ".venv\Scripts\python.exe" (
  echo  [setup] Creating a private Python folder for this project...
  %PY% -m venv .venv
)
set "VPY=.venv\Scripts\python.exe"
if not exist "%VPY%" goto venvfail

if not exist ".venv\.installed" (
  echo.
  echo  [setup] Downloading packages. First time only, takes 2-3 minutes.
  echo.
  "%VPY%" -m pip install --upgrade pip
  "%VPY%" -m pip install -r requirements.txt
  if errorlevel 1 goto pipfail
  echo done> ".venv\.installed"
)

REM ---------- 3. go ----------
echo.
echo  Open Subway Surfers and CLICK ON THE GAME so it has keyboard focus.
echo  Then stand back so your whole body is in the webcam.
echo.
echo  Press Q in the camera window to quit, C to recalibrate.
echo.
"%VPY%" main.py %*
echo.
echo  Closed. You can shut this window.
pause
exit /b 0

:nopython
echo  [X] Python is not installed on this computer.
echo.
echo      1. Download it: https://www.python.org/downloads/
echo      2. Run the installer and TICK "Add python.exe to PATH"
echo      3. Restart your computer, then double-click run.bat again
echo.
pause
exit /b 1

:venvfail
echo  [X] Could not create the Python environment.
echo      Try running this file as Administrator (right-click - Run as administrator).
echo.
pause
exit /b 1

:pipfail
echo.
echo  [X] Package download failed. Usually this is the internet connection,
echo      or a Python version that is too new/old. Python 3.10 - 3.13 works best.
echo.
pause
exit /b 1
