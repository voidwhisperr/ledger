@echo off
rem Ledger launcher: start the desktop build (or the source) without keeping a console.
cd /d "%~dp0"
if exist "Ledger.exe" (
  start "" "Ledger.exe" %*
  exit /b 0
)
if exist "%~dp0Ledger-Plus\LedgerPlus.exe" (
  start "" "%~dp0Ledger-Plus\LedgerPlus.exe" --tray %*
  exit /b 0
)
where pythonw >nul 2>&1
if errorlevel 1 (
  echo [ERROR] Ledger.exe not found and pythonw not installed.
  pause
  exit /b 1
)
start "" pythonw "%~dp0game_tracker.py"
