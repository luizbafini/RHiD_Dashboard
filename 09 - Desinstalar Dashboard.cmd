@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
 echo Execute 01 - Instalar Dependencias.cmd antes deste passo.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0desinstalar_dashboard.py"
set "RHID_UNINSTALL_RESULT=%errorlevel%"
cd /d "%TEMP%"
if not "%RHID_UNINSTALL_RESULT%"=="0" pause
exit /b %RHID_UNINSTALL_RESULT%
