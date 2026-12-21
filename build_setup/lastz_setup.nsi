Unicode true
!ifndef SRC_DIR
  !define SRC_DIR "..\dist\lastz-companion"
!endif
!ifndef OUT_FILE
  !define OUT_FILE "..\dist\lastz-companion-setup.exe"
!endif
SetCompressor /SOLID lzma
Name "lastz-companion"
OutFile "${OUT_FILE}"
InstallDir "$LOCALAPPDATA\Programs\lastz-companion"
RequestExecutionLevel user
ShowInstDetails show

Page directory
Page instfiles
UninstPage uninstConfirm
UninstPage instfiles

Section "Instalar"
  SetOutPath $INSTDIR
  File /r "${SRC_DIR}\*.*"
  CreateDirectory "$SMPROGRAMS\lastz-companion"
  CreateShortcut "$SMPROGRAMS\lastz-companion\lastz-companion.lnk" "$INSTDIR\INICIAR.bat"
  CreateShortcut "$DESKTOP\lastz-companion.lnk" "$INSTDIR\INICIAR.bat"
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
