@echo off
powershell.exe -NoProfile -STA -File "%~dp0Account-List.ps1"
if errorlevel 1 pause
