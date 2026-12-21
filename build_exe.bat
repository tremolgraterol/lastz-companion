@echo off
REM ============================================================
REM  build_exe.bat — compila UN SOLO exe grafico (sin consola)
REM  -> dist_pkg\lastz-companion.exe + paquete dist\lastz-companion\
REM     + dist\lastz-companion.zip  (~74MB)
REM ============================================================
setlocal
cd /d %~dp0bot
if not exist ..\dist_pkg mkdir ..\dist_pkg

echo Compilando lastz-companion.exe (PyInstaller --noconsole --onefile)...
python -m PyInstaller --noconfirm --onefile --noconsole --name lastz-companion ^
  --add-data "%CD%\agent\agent.js;agent" ^
  --add-data "%CD%\game_api.md;." ^
  --add-data "%CD%\tech_names.json;." ^
  --add-data "%CD%\game_knowledge.md;." ^
  --distpath ..\dist_pkg --workpath ..\build_app --specpath ..\build_app ^
  app.py || goto err

echo.
echo Armando paquete dist\lastz-companion\...
if exist ..\dist\lastz-companion rmdir /s /q ..\dist\lastz-companion
mkdir ..\dist\lastz-companion\agent
copy /y ..\dist_pkg\lastz-companion.exe ..\dist\lastz-companion\ >nul
copy /y agent\agent.js ..\dist\lastz-companion\agent\ >nul
copy /y game_knowledge.md game_api.md tech_names.json config.json ..\dist\lastz-companion\ >nul
(
  echo @echo off
  echo cd /d %%~dp0
  echo start "" lastz-companion.exe
) > ..\dist\lastz-companion\INICIAR.bat
(
  echo @echo off
  echo cd /d %%~dp0
  echo start "" lastz-companion.exe --config
) > ..\dist\lastz-companion\CONFIGURAR.bat
(
  echo @echo off
  echo cd /d %%~dp0
  echo set "EXE=%%~dp0lastz-companion.exe"
  echo reg add "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v LastZCompanion /t REG_SZ /d "\"%%EXE%%\"" /f ^>nul
  echo set "STARTUP=%%APPDATA%%\Microsoft\Windows\Start Menu\Programs\Startup"
  echo (
  echo   echo @echo off
  echo   echo start "" "%%EXE%%"
  echo ) ^> "%%STARTUP%%\lastz_companion.bat"
  echo echo.
  echo echo  Listo — el bot arrancara solo con Windows.
  echo pause
) > ..\dist\lastz-companion\AUTOARRANQUE.bat
copy /y ..\LEEME.txt ..\dist\lastz-companion\ >nul

echo Comprimiendo zip...
cd ..\dist
python -X utf8 -c "import zipfile,os;src='lastz-companion';out='lastz-companion.zip';z=zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6);[z.write(os.path.join(r,f),os.path.relpath(os.path.join(r,f),src)) for r,_,fs in os.walk(src) for f in fs];z.close();print(out,round(os.path.getsize(out)/1e6,1),'MB')"
echo.
echo Listo: dist\lastz-companion\ y dist\lastz-companion.zip
exit /b 0
:err
echo ERROR compilando
exit /b 1
