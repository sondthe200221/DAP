@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Start-VietLegal.ps1" -Cpu
if errorlevel 1 pause
