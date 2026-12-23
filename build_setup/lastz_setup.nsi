Unicode true
!ifndef SRC_DIR
  !define SRC_DIR "..\dist\lastz-companion"
!endif
!ifndef OUT_FILE
  !define OUT_FILE "..\dist\lastz-companion-setup.exe"
!endif
!ifndef ICON_FILE
  !define ICON_FILE "..\img\lastz-companion.ico"
!endif

!include "MUI2.nsh"
!define MUI_ICON "${ICON_FILE}"
!define MUI_UNICON "${ICON_FILE}"

SetCompressor /SOLID lzma
Name "lastz-companion"
OutFile "${OUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\lastz-companion"
RequestExecutionLevel user
ShowInstDetails show

!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\lastz-companion.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Spanish"

Section "lastz-companion" SecApp
  SectionIn RO
  ; Cerrar instancia previa para poder actualizar archivos en uso
  nsExec::ExecToLog 'taskkill /F /T /IM lastz-companion.exe'
  Sleep 800

  SetOutPath $INSTDIR
  ; Preservar config.json existente en actualizaciones
  IfFileExists "$INSTDIR\config.json" 0 skip_cfg_bak
    CopyFiles /SILENT "$INSTDIR\config.json" "$TEMP\lastz_cfg_bak.json"
  skip_cfg_bak:

  File /r "${SRC_DIR}\*.*"

  IfFileExists "$TEMP\lastz_cfg_bak.json" 0 skip_cfg_restore
    CopyFiles /SILENT "$TEMP\lastz_cfg_bak.json" "$INSTDIR\config.json"
    Delete "$TEMP\lastz_cfg_bak.json"
  skip_cfg_restore:

  nsExec::ExecToLog 'powershell -NoProfile -Command "Unblock-File -Path \"$INSTDIR\lastz-companion.exe\""'

  CreateDirectory "$SMPROGRAMS\lastz-companion"
  CreateShortcut "$SMPROGRAMS\lastz-companion\lastz-companion.lnk" \
    "$INSTDIR\lastz-companion.exe" "" "$INSTDIR\lastz-companion.ico" 0
  CreateShortcut "$DESKTOP\lastz-companion.lnk" \
    "$INSTDIR\lastz-companion.exe" "" "$INSTDIR\lastz-companion.ico" 0
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
SectionEnd

Section "Start with Windows" SecAutostart
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" \
    "LastZCompanion" '"$INSTDIR\lastz-companion.exe"'
SectionEnd

Section "Uninstall"
  nsExec::ExecToLog 'taskkill /F /T /IM lastz-companion.exe'
  Sleep 800
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "LastZCompanion"
  Delete "$SMSTARTUP\lastz_companion.bat"
  Delete "$SMPROGRAMS\lastz-companion\lastz-companion.lnk"
  RMDir "$SMPROGRAMS\lastz-companion"
  Delete "$DESKTOP\lastz-companion.lnk"
  RMDir /r $INSTDIR
SectionEnd
