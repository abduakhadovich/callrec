@echo off
rem CallRec Client o'rnatish: administrator huquqini so'raydi va install.ps1 ni ishga tushiradi
net session >nul 2>&1
if errorlevel 1 (
  powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
  exit /b
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
echo.
pause
