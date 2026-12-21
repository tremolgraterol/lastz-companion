@echo off
cd /d %~dp0
set "EXE=%~dp0lastz-companion.exe"
powershell -NoProfile -Command "Unblock-File '%EXE%'" >nul 2>&1
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v LastZCompanion /t REG_SZ /d "\"%EXE%\"" /f >nul
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
(
  echo @echo off
  echo powershell -NoProfile -Command "Unblock-File '\"%EXE%\"'" ^>nul 2^>^&1
  echo start "" "%EXE%"
) > "%STARTUP%\lastz_companion.bat"
echo.
echo  Listo - el bot arrancara solo con Windows.
pause
