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

REM ---- 0. Matar instancia vieja del bot (si quedo corriendo) -----------------
if exist "%TEMP%\lastz_auto_bot.lock" (
    for /f %%p in ('type "%TEMP%\lastz_auto_bot.lock"') do (
        tasklist /FI "PID eq %%p" /FO CSV /NH | findstr /I "python" >nul && taskkill /F /T /PID %%p >nul 2>&1
    )
    del /q "%TEMP%\lastz_auto_bot.lock" >nul 2>&1
    echo    Instancia anterior del bot detenida.
)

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
REM limpiar instalaciones viejas (.vbs deprecado en Win11 26H2, .lnk viejo)
if exist "%STARTUP%\lastz_auto_bot.vbs" del "%STARTUP%\lastz_auto_bot.vbs"
if exist "%STARTUP%\lastz-companion.lnk" del "%STARTUP%\lastz-companion.lnk"
if exist "%STARTUP%\lastz_auto_bot.lnk" del "%STARTUP%\lastz_auto_bot.lnk"
if exist "%STARTUP%\lastz_auto_bot.bat" del "%STARTUP%\lastz_auto_bot.bat"
REM via 1: Run key (reg add - cmd puro, siempre funciona; explorer lanza
REM        pythonw directo, sin consola -> no muere con el cierre de ventana)
reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v LastZAutoBot /t REG_SZ /d "\"%PYTHONW%\" -u \"%CD%\bot\auto_bot.py\"" /f >nul 2>&1
REM via 2: .bat en carpeta Startup -> wscript + .vbs = detach total
REM        ('start /min pythonw' ata al proceso al grupo de la consola y
REM         al cerrar la ventana lo mata — el .vbs lo desliga de verdad)
(
  echo @echo off
  echo wscript //nologo "%CD%\bot\auto_bot.vbs"
  echo echo %%date%% %%time%% lastz autostart ^>^> "%%TEMP%%\lastz_autostart.log"
) > "%STARTUP%\lastz_auto_bot.bat"
if exist "%STARTUP%\lastz_auto_bot.bat" (
    echo    OK auto-arranque instalado - Run key + Startup
) else (
    echo    Aviso: no se pudo crear la entrada en Startup - opcional, continua
)
goto bootdone
:noboot
echo    OK saltado - luego puedes hacerlo corriendo bot\auto_bot.bat
:bootdone

REM ---- 4. Prueba de conexion ----------------------------------------------
echo.
echo [4/4] Probando conexion con el juego...
tasklist /FI "IMAGENAME eq Survival.exe" /NH | findstr /I "Survival.exe" >nul
if errorlevel 1 (
    echo    Aviso: Survival.exe no esta abierto - abre el juego y prueba:
    echo        cd bot ^&^& python -u lastz_agent.py status
    echo      Con el juego abierto el vigilante -instalado arriba- actua solo.
) else (
    cd bot
    python -u lastz_agent.py status
    REM arrancar el vigilante YA - el autostart solo corre desde el
    REM proximo logon; sin esto el usuario instala y no pasa nada
    tasklist /FI "IMAGENAME eq pythonw.exe" /NH | findstr /I "pythonw" >nul
    if errorlevel 1 (
        wscript //nologo auto_bot.vbs
        echo    OK vigilante arrancado en segundo plano - desde ya el bot
        echo      actua solo mientras el juego este abierto. Al reiniciar
        echo      arranca solo - autostart.
    ) else (
        echo    Vigilante ya corriendo.
    )
    cd ..
)

echo.
echo  ================================================
echo   Instalacion completa / done
echo   Comandos: cd bot ^&^& python -u lastz_agent.py daily
echo   Estado visual: doble click en bot\dashboard.bat
echo   Docs: README.md (EN) / README.es.md (ES)
echo  ================================================
echo.
REM lanzar el panel de estado - el usuario VE que el bot trabaja
if exist "%CD%\bot\dashboard.py" (
    start "" pythonw "%CD%\bot\dashboard.py"
    echo    Panel de estado abierto - se actualiza solo.
)
echo.
echo   Presiona una tecla para cerrar / Press any key to close
pause >nul
