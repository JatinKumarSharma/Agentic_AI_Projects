; PVSE Studio Windows installer (NSIS 3, per-user, no admin prompt).
; Compiled by scripts/build-windows-installer.mjs; all paths come in as defines.
Unicode true
ManifestDPIAware true
SetCompressor /SOLID lzma

!include "MUI2.nsh"
!include "LogicLib.nsh"
!include "nsDialogs.nsh"
!include "WinMessages.nsh"

!ifndef APP_SOURCE
  !error "APP_SOURCE define is required"
!endif
!ifndef OUTFILE
  !error "OUTFILE define is required"
!endif
!ifndef ICON_ICO
  !error "ICON_ICO define is required"
!endif
!ifndef SIDEBAR_BMP
  !error "SIDEBAR_BMP define is required"
!endif
!ifndef HEADER_BMP
  !error "HEADER_BMP define is required"
!endif
!ifndef APP_VERSION
  !define APP_VERSION "1.0.0"
!endif
!ifndef APP_VERSION_4
  !define APP_VERSION_4 "1.0.0.0"
!endif
!ifndef ESTIMATED_SIZE_KB
  !define ESTIMATED_SIZE_KB 900000
!endif

!define APP_NAME "PVSE Studio"
!define APP_EXE "PVSE Studio.exe"
!define UNINST_EXE "Uninstall PVSE Studio.exe"
!define UNINSTALL_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\com.pvse.studio"
!define APP_KEY "Software\PVSE\PVSE Studio"

Name "${APP_NAME}"
Caption "${APP_NAME} ${APP_VERSION} Setup"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\PVSE Studio"
InstallDirRegKey HKCU "${APP_KEY}" "InstallLocation"
RequestExecutionLevel user
BrandingText "${APP_NAME}"
ShowInstDetails nevershow
ShowUninstDetails nevershow

VIProductVersion "${APP_VERSION_4}"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "FileDescription" "${APP_NAME} Setup"
VIAddVersionKey "FileVersion" "${APP_VERSION}"
VIAddVersionKey "CompanyName" "PVSE"
VIAddVersionKey "LegalCopyright" "PVSE"

!define MUI_ABORTWARNING
!define MUI_ICON "${ICON_ICO}"
!define MUI_UNICON "${ICON_ICO}"
!define MUI_WELCOMEFINISHPAGE_BITMAP "${SIDEBAR_BMP}"
!define MUI_UNWELCOMEFINISHPAGE_BITMAP "${SIDEBAR_BMP}"
!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_BITMAP "${HEADER_BMP}"
!define MUI_HEADERIMAGE_UNBITMAP "${HEADER_BMP}"

!define MUI_WELCOMEPAGE_TITLE "${APP_NAME} ${APP_VERSION}"
!define MUI_WELCOMEPAGE_TEXT "PVSE Studio builds finished videos on this PC: vector animation, building and house visualisation, and 3D characters.$\r$\n$\r$\nSetup installs PVSE Studio for your user account together with everything it runs on - the production engine, renderer, local Python and Node runtimes, ffmpeg and the headless browser - so no other setup is needed. It adds a desktop shortcut and a Start Menu entry.$\r$\n$\r$\nThe next page shows the minimum computer specs for local and API models, dense vs sparse models, and how to make a free Kaggle GPU key.$\r$\n$\r$\nClick Next to continue."
!define MUI_FINISHPAGE_TITLE "PVSE Studio is ready"
!define MUI_FINISHPAGE_TEXT "PVSE Studio ${APP_VERSION} is installed for this user. Open it from the desktop shortcut or Start Menu at any time.$\r$\n$\r$\nWhen it opens, connect a local model or one of your own API keys in Settings > Models & API keys. Demo videos are on the Home page."
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Open PVSE Studio now"
!define MUI_FINISHPAGE_SHOWREADME "$INSTDIR\resources\app\dist\renderer\setup-guide.html"
!define MUI_FINISHPAGE_SHOWREADME_TEXT "Open the full setup guide (models, specs, Kaggle key)"
!define MUI_FINISHPAGE_NOREBOOTSUPPORT

!ifndef GUIDE_TEXT
  !define GUIDE_TEXT "${__FILEDIR__}\BEFORE-YOU-START.txt"
!endif

!insertmacro MUI_PAGE_WELCOME
Page custom pvseGuidePageCreate pvseGuidePageLeave
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_UNPAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ReadRegStr $0 HKCU "${APP_KEY}" "InstallLocation"
  StrCmp $0 "" pvse_init_done
  StrCpy $INSTDIR $0
pvse_init_done:
FunctionEnd

Function pvseGuidePageCreate
  !insertmacro MUI_HEADER_TEXT "Before you start: models, specs and Kaggle" "One model is enough; cloud API or local, minimum computer specs, and a free Kaggle GPU key."
  nsDialogs::Create 1018
  Pop $0

  ${NSD_CreateLabel} 0 0 100% 10u "One model (cloud API key or local model) is enough for every task; a second is optional. Choose and connect them later in Settings."
  Pop $1

  ${NSD_CreateRichEdit} 0 12u 100% 138u ""
  Pop $2
  SendMessage $2 ${EM_SETREADONLY} 1 0

  InitPluginsDir
  File /oname=$PLUGINSDIR\pvse-before-you-start.txt "${GUIDE_TEXT}"
  FileOpen $3 "$PLUGINSDIR\pvse-before-you-start.txt" r
pvse_guide_loop:
  FileRead $3 $4
  StrCmp $4 "" pvse_guide_done
  SendMessage $2 ${EM_SETSEL} -1 -1
  SendMessage $2 ${EM_REPLACESEL} 1 "STR:$4"
  Goto pvse_guide_loop
pvse_guide_done:
  FileClose $3

  nsDialogs::Show
FunctionEnd

Function pvseGuidePageLeave
FunctionEnd

Section "Install ${APP_NAME}" SecInstall
  SetShellVarContext current
  ; Close a running copy so the application files can be replaced.
  nsExec::Exec 'taskkill /F /T /IM "${APP_EXE}"'
  Pop $0
  Sleep 500

  SetOutPath "$INSTDIR"
  File /r "${APP_SOURCE}/*"

  WriteUninstaller "$INSTDIR\${UNINST_EXE}"

  CreateShortcut "$DESKTOP\PVSE Studio.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL "" "Build vector animation, building visualisation and 3D character videos locally"
  CreateDirectory "$SMPROGRAMS\PVSE Studio"
  CreateShortcut "$SMPROGRAMS\PVSE Studio\PVSE Studio.lnk" "$INSTDIR\${APP_EXE}" "" "$INSTDIR\${APP_EXE}" 0 SW_SHOWNORMAL "" "PVSE Studio"
  CreateShortcut "$SMPROGRAMS\PVSE Studio\Setup Guide (Models and Kaggle).lnk" "$INSTDIR\resources\app\dist\renderer\setup-guide.html"
  CreateShortcut "$SMPROGRAMS\PVSE Studio\Uninstall PVSE Studio.lnk" "$INSTDIR\${UNINST_EXE}"

  WriteRegStr HKCU "${APP_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayName" "${APP_NAME}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayVersion" "${APP_VERSION}"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "Publisher" "PVSE"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "DisplayIcon" "$INSTDIR\${APP_EXE},0"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL_KEY}" "UninstallString" '"$INSTDIR\${UNINST_EXE}"'
  WriteRegStr HKCU "${UNINSTALL_KEY}" "QuietUninstallString" '"$INSTDIR\${UNINST_EXE}" /S'
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "NoRepair" 1
  WriteRegDWORD HKCU "${UNINSTALL_KEY}" "EstimatedSize" ${ESTIMATED_SIZE_KB}
SectionEnd

Section "Uninstall"
  SetShellVarContext current
  nsExec::Exec 'taskkill /F /T /IM "${APP_EXE}"'
  Pop $0
  Sleep 500

  Delete "$DESKTOP\PVSE Studio.lnk"
  Delete "$SMPROGRAMS\PVSE Studio\PVSE Studio.lnk"
  Delete "$SMPROGRAMS\PVSE Studio\Setup Guide (Models and Kaggle).lnk"
  Delete "$SMPROGRAMS\PVSE Studio\Uninstall PVSE Studio.lnk"
  RMDir "$SMPROGRAMS\PVSE Studio"

  DeleteRegKey HKCU "${UNINSTALL_KEY}"
  DeleteRegKey HKCU "${APP_KEY}"

  RMDir /r "$INSTDIR"
SectionEnd
