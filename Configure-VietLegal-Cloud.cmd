@echo off
powershell.exe -NoProfile -File "%~dp0Configure-VietLegal-Cloud.ps1"
if errorlevel 1 pause
