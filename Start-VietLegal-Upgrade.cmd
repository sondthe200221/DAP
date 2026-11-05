@echo off
powershell.exe -NoProfile -File "%~dp0Start-VietLegal-Upgrade.ps1"
if errorlevel 1 pause
