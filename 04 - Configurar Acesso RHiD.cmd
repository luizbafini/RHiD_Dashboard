@echo off
chcp 65001 >nul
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
"%~dp0.venv\Scripts\python.exe" configurar_acesso_portatil.py
if errorlevel 1 echo Procedimento nao concluido. Confira a mensagem acima.
pause
