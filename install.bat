@echo off
REM ============================================================
REM  lastz-companion - instalador de un click / one-click installer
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

REM ---- 1. Python (auto-instala: winget o descarga directa) ---------------
echo [1/4] Verificando Python / Checking Python...
where python >nul 2>&1
if not errorlevel 1 goto havepython
echo    Python no encontrado - instalando automatico...
echo    Python not found - auto-installing...

REM via A: winget (si existe)
where winget >nul 2>&1
if errorlevel 1 goto nodl
winget install Python.Python.3.13 -e --silent --accept-source-agreements --accept-package-agreements
if errorlevel 1 goto nodl
goto findpython

REM via B: descarga directa del instalador oficial (sin winget)
:nodl
echo    winget no disponible - descargando instalador oficial...
echo    winget unavailable - downloading official installer...
set "PYURL=https://www.python.org/ftp/python/3.13.7/python-3.13.7-amd64.exe"
set "PYSETUP=%TEMP%\python_installer.exe"
where curl >nul 2>&1
if not errorlevel 1 (
    curl -sSL -o "%PYSETUP%" "%PYURL%"
) else (
    powershell -NoProfile -Command "[Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest -Uri '%PYURL%' -OutFile '%PYSETUP%' -UseBasicParsing"
)
if not exist "%PYSETUP%" goto nopython
echo    Instalando Python silencioso / Installing Python silently...
"%PYSETUP%" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0 Include_launcher=0
if errorlevel 1 goto nopython
del "%PYSETUP%" >nul 2>&1

:findpython
REM el PATH nuevo no llega a esta ventana - buscar el exe directo
for /f "delims=" %%p in ('dir /b /s "%LOCALAPPDATA%\Programs\Python\Python313\python.exe" 2^>nul') do set PYDIR=%%~dpp
if defined PYDIR (
    set "PATH=%PYDIR%;%PYDIR%Scripts;%PATH%"
    goto havepython
)
set "PATH=%LOCALAPPDATA%\Programs\Python\Python313;%LOCALAPPDATA%\Programs\Python\Python313\Scripts;%PATH%"
where python >nul 2>&1
if errorlevel 1 goto nopython
:havepython
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYV=%%v
echo    OK Python %PYV%
goto pyok
:nopython
echo    X No se pudo instalar Python automaticamente.
echo      Instalalo a mano: https://www.python.org/downloads/
echo      ^(marca "Add python.exe to PATH"^)  /  tick "Add python.exe to PATH"
echo      Could not auto-install. Install manually and tick "Add to PATH".
echo.
echo    Presiona una tecla para salir / Press any key to exit
pause >nul
exit /b 1
:pyok

REM ---- 2. Dependencias ----------------------------------------------------
echo.
echo [2/4] Instalando dependencias (frida)...
python -m pip install --upgrade frida --quiet
if errorlevel 1 (
    echo    X pip fallo. Revisa tu conexion y reintenta.
    echo.
    echo    Presiona una tecla para salir / Press any key to exit
    pause >nul
    exit /b 1
)
python -c "import frida" >nul 2>&1
if errorlevel 1 (
    echo    X frida no importa correctamente.
    echo.
    echo    Presiona una tecla para salir / Press any key to exit
    pause >nul
    exit /b 1
)
echo    OK frida instalado

REM ---- 3. Auto-arranque con Windows (opcional) ----------------------------
echo.
set /p BOOT=[3/4] Arrancar el bot con Windows? / Start with Windows? [Y/n]:
if /i "%BOOT%"=="n" goto noboot
for /f "delims=" %%p in ('where pythonw 2^>nul') do set PYTHONW=%%p
if not defined PYTHONW (
    echo    X pythonw.exe no esta en PATH - instala Python oficial marcando
    echo      "Add python.exe to PATH". Auto-arranque omitido.
    goto bootdone
)
set "STARTUP=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
REM limpiar instalaciones viejas (el .vbs ya no sirve: VBScript deprecado)
if exist "%STARTUP%\lastz_auto_bot.vbs" del "%STARTUP%\lastz_auto_bot.vbs"
if exist "%STARTUP%\lastz-companion.lnk" del "%STARTUP%\lastz-companion.lnk"
if exist "%STARTUP%\lastz_auto_bot.lnk" del "%STARTUP%\lastz_auto_bot.lnk"
REM via 1: acceso directo en carpeta Inicio -> pythonw (sin ventana)
powershell -NoProfile -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('%STARTUP%\lastz_auto_bot.lnk'); $s.TargetPath='%PYTHONW%'; $s.Arguments='-u \"%CD%\bot\auto_bot.py\"'; $s.WorkingDirectory='%CD%\bot'; $s.WindowStyle=7; $s.Save()"
REM via 2: Run key (respaldo - el lockfile deduplica si ambas corren)
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v LastZAutoBot /t REG_SZ /d "\"%PYTHONW%\" -u \"%CD%\bot\auto_bot.py\"" /f >nul 2>&1
if exist "%STARTUP%\lastz_auto_bot.lnk" (
    echo    OK auto-arranque instalado (acceso directo + Run key)
) else (
    echo    Aviso: no se pudo crear el acceso directo - opcional, continua
)
goto bootdone
:noboot
echo    OK saltado - luego puedes hacerlo creando un acceso directo
echo      a pythonw.exe -u bot\auto_bot.py en shell:startup
:bootdone

REM ---- 4. Prueba de conexion ----------------------------------------------
echo.
echo [4/4] Probando conexion con el juego...
tasklist /FI "IMAGENAME eq Survival.exe" /NH | findstr /I "Survival.exe" >nul
if errorlevel 1 (
    echo    Aviso: Survival.exe no esta abierto - abre el juego y prueba:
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
echo   Presiona una tecla para cerrar / Press any key to close
pause >nul
