@echo off
cd /d %~dp0
powershell -NoProfile -Command "Unblock-File '%~dp0lastz-companion.exe'" >nul 2>&1
start "" lastz-companion.exe --config
