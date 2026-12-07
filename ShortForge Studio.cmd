@echo off
setlocal
set "STUDIO_DATA=%LOCALAPPDATA%\ShortForge"
if defined SHORTFORGE_HOME set "STUDIO_DATA=%SHORTFORGE_HOME%"
if not exist "%STUDIO_DATA%\runtime\Scripts\pythonw.exe" (
  echo Run setup.ps1 first.
  pause
  exit /b 1
)
start "" "%STUDIO_DATA%\runtime\Scripts\pythonw.exe" "%~dp0shortforge.py" studio
