@echo off
REM ============================================================
REM  lastz-companion — instalador de un click / one-click installer
REM  - verifica Python  - instala dependencias pip
REM  - ofrece auto-arranque con Windows  - prueba la conexion
REM ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"
title lastz-companion installer

echo.
echo  ================================================
echo   lastz-companion - instalador / installer
echo  ================================================
echo.

REM ---- 1. Python ----------------------------------------------------------
echo [1/4] Verificando Python...
where python >nul 2>&1
if errorlevel 1 (
    echo    X Python no encontrado.
    echo      Instalalo desde https://www.python.org/downloads/
    echo      ^(marca "Add python.exe to PATH"^) o ejecuta:
    echo          winget install Python.Python.3.13
    echo.
    echo      Install Python from https://www.python.org/downloads/
    pause
    exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYV=%%v
echo    OK Python %PYV%

REM ---- 2. Dependencias ----------------------------------------------------
echo.
echo [2/4] Instalando dependencias (frida)...
python -m pip install --upgrade frida --quiet
if errorlevel 1 (
    echo    X pip fallo. Revisa tu conexion y reintenta.
    pause
    exit /b 1
)
python -c "import frida" >nul 2>&1
if errorlevel 1 (
    echo    X frida no importa correctamente.
    pause
    exit /b 1
)
echo    OK frida instalado

REM ---- 3. Auto-arranque con Windows (opcional) ----------------------------
echo.
set /p BOOT=[3/4] Arrancar el bot automaticamente con Windows? [S/n]:
if /i "%BOOT%"=="n" goto noboot
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP%\lastz-companion.lnk'); $s.TargetPath='%CD%\bot\auto_bot.vbs'; $s.WorkingDirectory='%CD%\bot'; $s.Save()"
if exist "%STARTUP%\lastz-companion.lnk" (
    echo    OK acceso directo en Inicio de Windows
) else (
    echo    Aviso: no se pudo crear el acceso directo — opcional, continua
)
goto bootdone
:noboot
echo    OK saltado — luego puedes hacerlo creando un acceso directo
echo      a bot\auto_bot.vbs en shell:startup
:bootdone

REM ---- 4. Prueba de conexion ----------------------------------------------
echo.
echo [4/4] Probando conexion con el juego...
tasklist /FI "IMAGENAME eq Survival.exe" /NH | findstr /I "Survival.exe" >nul
if errorlevel 1 (
    echo    Aviso: Survival.exe no esta abierto — abre el juego y prueba:
    echo        cd bot ^&^& python -u lastz_agent.py status
) else (
    cd bot
    python -u lastz_agent.py status
    cd ..
)

echo.
echo  ================================================
echo   Instalacion completa / done
echo   Comandos: cd bot ^&^& python -u lastz_agent.py daily
echo   Docs: README.md (EN) / README.es.md (ES)
echo  ================================================
echo.
pause
