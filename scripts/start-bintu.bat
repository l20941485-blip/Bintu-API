@echo off
setlocal

set "SCRIPT_DIR=%~dp0"
set "PS1_PATH=%SCRIPT_DIR%install-bintu.ps1"

if not exist "%PS1_PATH%" (
  echo Missing %PS1_PATH%
  exit /b 1
)

where pwsh >nul 2>nul
if %errorlevel% equ 0 (
  pwsh -NoProfile -ExecutionPolicy Bypass -File "%PS1_PATH%" -Run %*
) else (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1_PATH%" -Run %*
)
