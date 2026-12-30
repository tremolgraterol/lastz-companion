@echo off
REM ============================================================
REM  build_exe.bat — compila UN SOLO exe grafico (sin consola)
REM  -> dist_pkg\lastz-companion.exe + paquete dist\lastz-companion\
REM     + dist\lastz-companion.zip  (~74MB)
REM ============================================================
setlocal
cd /d %~dp0bot
taskkill /F /IM lastz-companion.exe >nul 2>&1
if not exist ..\dist_pkg mkdir ..\dist_pkg
if exist ..\dist_pkg\lastz-companion rmdir /s /q ..\dist_pkg\lastz-companion
if exist ..\dist_pkg\lastz-companion.exe del /q ..\dist_pkg\lastz-companion.exe

echo Compilando lastz-companion.exe (PyInstaller --noconsole --onedir)...
python -m PyInstaller --noconfirm --onedir --noconsole --name lastz-companion ^
  --icon "%CD%\..\img\lastz-companion.ico" ^
  --add-data "%CD%\agent\agent.js;agent" ^
  --add-data "%CD%\game_api.md;." ^
  --add-data "%CD%\tech_names.json;." ^
  --add-data "%CD%\game_knowledge.md;." ^
  --add-data "%CD%\..\img\lastz-companion.ico;." ^
  --add-data "%CD%\..\img\themes;img\themes" ^
  --distpath ..\dist_pkg --workpath ..\build_app --specpath ..\build_app ^
  app.py || goto err

echo.
echo Armando paquete dist\lastz-companion\...
taskkill /F /IM lastz-companion.exe >nul 2>&1
if exist ..\dist\lastz-companion rmdir /s /q ..\dist\lastz-companion
mkdir ..\dist\lastz-companion\agent
robocopy ..\dist_pkg\lastz-companion\_internal ..\dist\lastz-companion\_internal /E /NFL /NDL /NJH /NJS /NP >nul
copy /y ..\dist_pkg\lastz-companion\lastz-companion.exe ..\dist\lastz-companion\ >nul
copy /y agent\agent.js ..\dist\lastz-companion\agent\ >nul
copy /y game_knowledge.md ..\dist\lastz-companion\ >nul
copy /y game_api.md ..\dist\lastz-companion\ >nul
copy /y tech_names.json ..\dist\lastz-companion\ >nul
copy /y config.json ..\dist\lastz-companion\ >nul
copy /y ..\pkg\INICIAR.bat ..\dist\lastz-companion\ >nul
copy /y ..\pkg\CONFIGURAR.bat ..\dist\lastz-companion\ >nul
copy /y ..\pkg\AUTOARRANQUE.bat ..\dist\lastz-companion\ >nul
copy /y ..\LEEME.txt ..\dist\lastz-companion\ >nul
copy /y ..\VERSION ..\dist\lastz-companion\ >nul
copy /y ..\img\lastz-companion.ico ..\dist\lastz-companion\ >nul
if not exist ..\dist\lastz-companion\img\themes mkdir ..\dist\lastz-companion\img\themes
robocopy ..\img\themes ..\dist\lastz-companion\img\themes /E /NFL /NDL /NJH /NJS /NP >nul

echo Comprimiendo zip...
cd ..\dist
python -X utf8 -c "import zipfile,os;src='lastz-companion';out='lastz-companion.zip';z=zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6);[z.write(os.path.join(r,f),os.path.relpath(os.path.join(r,f),src)) for r,_,fs in os.walk(src) for f in fs];z.close();print(out,round(os.path.getsize(out)/1e6,1),'MB')"
echo.
echo Listo: dist\lastz-companion\ y dist\lastz-companion.zip
exit /b 0
:err
echo ERROR compilando
exit /b 1
