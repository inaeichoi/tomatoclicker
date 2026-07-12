@echo off
setlocal
set "APP_DIR=%~dp0"
set "CODEX_PY=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"

where py >nul 2>nul
if not errorlevel 1 (
  py -3 -c "import tkinter as tk; tk.Tcl()" >nul 2>nul
  if not errorlevel 1 (
    py -3 "%APP_DIR%tomato_clicker_widget.py"
    exit /b %ERRORLEVEL%
  )
)

where python >nul 2>nul
if not errorlevel 1 (
  python -c "import tkinter as tk; tk.Tcl()" >nul 2>nul
  if not errorlevel 1 (
    python "%APP_DIR%tomato_clicker_widget.py"
    exit /b %ERRORLEVEL%
  )
)

if exist "%CODEX_PY%" (
  "%CODEX_PY%" -c "import tkinter as tk; tk.Tcl()" >nul 2>nul
  if not errorlevel 1 (
    "%CODEX_PY%" "%APP_DIR%tomato_clicker_widget.py"
    exit /b %ERRORLEVEL%
  )
)

echo No Tkinter-capable Python was found.
echo Install Python from https://www.python.org/downloads/windows/ and run this file again.
exit /b 1
