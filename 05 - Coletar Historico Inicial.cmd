@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
 echo Execute 01 - Instalar Dependencias.cmd antes deste passo.
 pause
 exit /b 1
)
if not exist "%~dp0.postgresql\ativo.json" (
 echo Execute 02 - Configurar Instalacao.cmd antes deste passo.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0carga_inicial.py"
if errorlevel 1 goto falha
if not exist "%~dp003 - Iniciar Dashboard.cmd" goto ausente
choice /C SN /N /M "Todas as configuracoes concluidas com sucesso, deseja abrir a Aplicacao (S/N): "
if errorlevel 2 goto nao
if errorlevel 1 goto abrir
goto nao
:abrir
"%ComSpec%" /D /C exit /B 0
start "Dashboard RHiD" /D "%~dp0" "%ComSpec%" /D /C call "%~dp003 - Iniciar Dashboard.cmd"
if errorlevel 1 goto falha
exit /b 0
:nao
echo Desta forma, você precisa executar o arquivo "03 - Iniciar Dashboard" manualmente, para inicializar o sistema!
pause
exit /b 0
:ausente
echo Falta 03 - Iniciar Dashboard.cmd nesta pasta. Extraia o pacote completo.
pause
exit /b 1
:falha
echo Procedimento nao concluido. Confira a mensagem e a pasta diagnosticos.
pause
exit /b 1
