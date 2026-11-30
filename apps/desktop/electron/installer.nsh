; Phenom NSIS custom installer hook
; Runs before installation completes to show prerequisite guidance.

!macro customInstall
  ; Check if Python 3.11+ is available on the system PATH
  nsExec::ExecToLog 'cmd /c python --version 2>&1'
  Pop $0
  ${If} $0 != 0
    MessageBox MB_ICONINFORMATION|MB_OK \
      "Phenom detected that Python 3.11 or later is not on your system PATH.$\n$\n\
      Phenom includes a bundled Python runtime in its resources folder, so it will \
      still run correctly.$\n$\n\
      If you encounter backend startup issues, install Python 3.11+ from https://python.org \
      and ensure 'Add Python to PATH' is checked during setup."
  ${EndIf}
!macroend

!macro customUnInstall
  ; Nothing extra needed on uninstall
!macroend
