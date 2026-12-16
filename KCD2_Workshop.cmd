@echo off
setlocal
cd /d "%~dp0"
if exist "%USERPROFILE%\miniconda3\python.exe" (
  "%USERPROFILE%\miniconda3\python.exe" "%~dp0workshop_gui.py"
  if errorlevel 1 pause
  exit /b
)
where py.exe >nul 2>nul
if errorlevel 1 (
  echo Install Python 3.11 or newer with Tcl/Tk, then reopen this launcher.
  pause
  exit /b 1
)
py -3 "%~dp0workshop_gui.py"
if errorlevel 1 pause
