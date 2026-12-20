@echo off
cd /d %~dp0
python -u auto_bot.py
echo.
echo Presiona una tecla para cerrar / Press any key to close
pause >nul
