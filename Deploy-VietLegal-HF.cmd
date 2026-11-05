@echo off
powershell.exe -NoProfile -File "%~dp0Deploy-VietLegal-HF.ps1"
if errorlevel 1 pause
