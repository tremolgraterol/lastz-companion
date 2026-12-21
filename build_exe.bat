@echo off
REM ============================================================
REM  build_exe.bat — compila los 4 exe con PyInstaller y arma
REM  dist\lastz-companion\ + lastz-companion.zip
REM ============================================================
setlocal
cd /d %~dp0bot
if not exist ..\dist_pkg mkdir ..\dist_pkg

echo [1/4] lastz_agent.exe (worker — el grande, ~70MB)
python -m PyInstaller --noconfirm --onefile --name lastz_agent ^
  --add-data "%CD%\agent\agent.js;agent" ^
  --add-data "%CD%\game_api.md;." ^
  --add-data "%CD%\tech_names.json;." ^
  --add-data "%CD%\game_knowledge.md;." ^
  --distpath ..\dist_pkg --workpath ..\build_pkg --specpath ..\build_pkg ^
  lastz_agent.py || goto err

echo [2/4] auto_bot.exe (watchdog)
python -m PyInstaller --noconfirm --onefile --name auto_bot ^
  --distpath ..\dist_pkg --workpath ..\build_pkg2 --specpath ..\build_pkg2 ^
  auto_bot.py || goto err

echo [3/4] dashboard.exe (panel)
python -m PyInstaller --noconfirm --onefile --name dashboard ^
  --distpath ..\dist_pkg --workpath ..\build_pkg3 --specpath ..\build_pkg3 ^
  dashboard.py || goto err

echo [4/4] config_gui.exe (ajustes)
python -m PyInstaller --noconfirm --onefile --name config_gui ^
  --distpath ..\dist_pkg --workpath ..\build_pkg4 --specpath ..\build_pkg4 ^
  config_gui.py || goto err

echo.
echo Copiando al paquete...
if not exist ..\dist\lastz-companion mkdir ..\dist\lastz-companion
copy /y ..\dist_pkg\*.exe ..\dist\lastz-companion\ >nul
if not exist ..\dist\lastz-companion\agent mkdir ..\dist\lastz-companion\agent
copy /y agent\agent.js ..\dist\lastz-companion\agent\ >nul
copy /y game_knowledge.md game_api.md tech_names.json config.json ..\dist\lastz-companion\ >nul
copy /y ..\dist\lastz-companion\*.bat ..\dist\lastz-companion\*.vbs ..\dist\lastz-companion\LEEME.txt ..\dist\lastz-companion\ 2>nul

echo Comprimiendo zip...
cd ..\dist
python -X utf8 -c "import zipfile,os;src='lastz-companion';out='lastz-companion.zip';z=zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6);[z.write(os.path.join(r,f),os.path.relpath(os.path.join(r,f),src)) for r,_,fs in os.walk(src) for f in fs];z.close();print(out,round(os.path.getsize(out)/1e6,1),'MB')"
echo.
echo Listo: dist\lastz-companion\ y dist\lastz-companion.zip
exit /b 0
:err
echo ERROR compilando
exit /b 1
