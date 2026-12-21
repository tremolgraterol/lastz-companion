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

!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Spanish"

Section "Install"
  SetOutPath $INSTDIR
  File /r "${SRC_DIR}\*.*"
  CreateDirectory "$SMPROGRAMS\lastz-companion"
  CreateShortcut "$SMPROGRAMS\lastz-companion\lastz-companion.lnk" \
    "$INSTDIR\INICIAR.bat" "" "$INSTDIR\lastz-companion.exe" 0
  CreateShortcut "$DESKTOP\lastz-companion.lnk" \
    "$INSTDIR\INICIAR.bat" "" "$INSTDIR\lastz-companion.exe" 0
  WriteUninstaller "$INSTDIR\Desinstalar.exe"
  IfSilent skip_launch
  ExecShell "open" "$INSTDIR\INICIAR.bat"
  skip_launch:
SectionEnd

Section "Uninstall"
  Delete "$SMPROGRAMS\lastz-companion\lastz-companion.lnk"
  RMDir "$SMPROGRAMS\lastz-companion"
  Delete "$DESKTOP\lastz-companion.lnk"
  RMDir /r $INSTDIR
SectionEnd
