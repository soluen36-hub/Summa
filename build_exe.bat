@echo off
rem ============================================================================
rem  Summa - gerar o Summa.exe (Windows).
rem
rem  Precisa da pasta .venv criada pelo instalador_windows.bat (rode ele uma vez antes).
rem
rem    build_exe.bat          -> UM arquivo so: dist\Summa.exe (tudo dentro dele)
rem    build_exe.bat pasta    -> pasta dist\Summa\ (abre mais rapido; copie a pasta toda)
rem ============================================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Summa - gerar .exe

if not exist ".venv\Scripts\python.exe" (
    echo [Summa] Nao achei a pasta .venv. Rode primeiro o instalador_windows.bat.
    pause
    exit /b 1
)
set "PY=.venv\Scripts\python.exe"

set "MODE=--onefile"
set "RESULT=dist\Summa.exe"
if /i "%~1"=="pasta" (
    set "MODE=--onedir"
    set "RESULT=dist\Summa\Summa.exe"
)

echo [Summa] Instalando o PyInstaller no ambiente do Summa...
"%PY%" -m pip install --upgrade pyinstaller
if errorlevel 1 goto :falhou

echo [Summa] Gerando o programa (pode levar alguns minutos)...
"%PY%" -m PyInstaller --noconfirm --clean --windowed %MODE% --name Summa ^
    --icon "assets\summa.ico" ^
    --add-data "assets;assets" ^
    --add-data "leitor\locales;leitor\locales" ^
    run.pyw
if errorlevel 1 goto :falhou

echo.
echo [Summa] Pronto: %RESULT%
echo [Summa] Erros ficam em erro_log.txt, na mesma pasta do Summa.exe.
explorer /select,"%RESULT%"
exit /b 0

:falhou
echo.
echo [Summa] Nao foi possivel gerar o .exe. Veja as mensagens acima.
pause
exit /b 1
