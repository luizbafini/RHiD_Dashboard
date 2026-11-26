@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
if not exist "%~dp0.venv\Scripts\python.exe" (
 echo Execute 01 - Instalar Dependencias.cmd antes deste passo.
 pause
 exit /b 1
)
"%~dp0.venv\Scripts\python.exe" "%~dp0configurar_hibrido.py"
if errorlevel 1 goto falha
if not exist "%~dp005 - Coletar Historico Inicial.cmd" goto ausente
choice /C SN /N /M "Configuracao do sistema concluida com sucesso, deseja realizar a Analise e Coleta Inicial das Informacoes (S/N): "
if errorlevel 2 goto nao
if errorlevel 1 goto abrir
goto nao
:abrir
"%ComSpec%" /D /C exit /B 0
start "Dashboard RHiD" /D "%~dp0" "%ComSpec%" /D /C call "%~dp005 - Coletar Historico Inicial.cmd"
if errorlevel 1 goto falha
exit /b 0
:nao
echo Desta forma, você precisa executar o arquivo "05 - Coletar Historico Inicial" manualmente, para prosseguir com a analise dos dados e finalizar a configuracao!
pause
exit /b 0
:ausente
echo Falta 05 - Coletar Historico Inicial.cmd nesta pasta. Extraia o pacote completo.
pause
exit /b 1
:falha
echo Procedimento nao concluido. Confira a mensagem e a pasta diagnosticos.
pause
exit /b 1
