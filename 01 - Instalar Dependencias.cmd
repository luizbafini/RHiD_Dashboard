@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0instalar_runtime_windows.ps1"
if errorlevel 1 goto falha
if not exist "%~dp002 - Configurar Instalacao.cmd" goto ausente
choice /C SN /N /M "Instacalao das dependencias concluida com sucesso, deseja realizar a configuracao da Aplicacao (S/N): "
if errorlevel 2 goto nao
if errorlevel 1 goto abrir
goto nao
:abrir
"%ComSpec%" /D /C exit /B 0
start "Dashboard RHiD" /D "%~dp0" "%ComSpec%" /D /C call "%~dp002 - Configurar Instalacao.cmd"
if errorlevel 1 goto falha
exit /b 0
:nao
echo Desta forma, você precisa executar o arquivo "02 - Configurar Instalacao" manualmente, para prosseguir com a configuracao!
pause
exit /b 0
:ausente
echo Falta 02 - Configurar Instalacao.cmd nesta pasta. Extraia o pacote completo.
pause
exit /b 1
:falha
echo Procedimento nao concluido. Confira a mensagem e a pasta diagnosticos.
pause
exit /b 1
