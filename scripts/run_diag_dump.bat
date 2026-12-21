@echo off
setlocal
cd /d %~dp0\..

if not exist .venv (
  echo Creating venv...
  py -3 -m venv .venv 2>nul || python -m venv .venv
)

call .venv\Scripts\activate
pip install -r requirements.txt >nul

set PASS=
if exist telemetry.passphrase (
  set /p PASS=<telemetry.passphrase
)

if "%PASS%"=="" (
  set /p PASS=Enter SC telemetry passphrase: 
)

echo.
echo Connecting to Star Citizen telemetry at 127.0.0.1:2942 ...
echo (Make sure SC is running, telemetry enabled, and you are spawned in.)
echo.
python -m core.telemetry.dump --passphrase "%PASS%"
echo.
pause
