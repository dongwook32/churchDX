@echo off
powershell.exe -NoLogo -NoProfile -STA -File "%~dp0Show-CloudAccounts.ps1"
if errorlevel 1 pause
