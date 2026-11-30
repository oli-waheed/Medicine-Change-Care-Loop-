@echo off
rem Starts the app; see start.ps1. Double-click, or run: start.bat demo ^| real ^| test
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
