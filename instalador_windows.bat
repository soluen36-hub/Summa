@echo off
rem ============================================================================
rem  Summa - instalar (se precisar) e rodar, com um clique. Windows.
rem
rem  1) Procura o Python 3.14. Se nao achar, baixa o instalador oficial (curl) e abre.
rem  2) Cria a pasta .venv (ambiente so do Summa) e instala o requirements.txt.
rem  3) Abre o Summa com pythonw, sem janela de terminal.
rem
rem  Para mudar a versao: troque PY_VERSION, PY_MINOR e o numero em PY_CHECK.
rem ============================================================================
setlocal EnableExtensions
cd /d "%~dp0"
title Summa

set "PY_VERSION=3.14.8"
set "PY_MINOR=3.14"
set "PY_CHECK=import sys; sys.exit(0 if sys.version_info[:2] == (3, 14) else 1)"
set "TRIED_INSTALL=0"

:detectar
set "PY="

rem a) lancador "py" do Windows
for /f "usebackq delims=" %%i in (`py -%PY_MINOR% -c "import sys; print(sys.executable)" 2^>nul`) do set "PY=%%i"
if defined PY goto :python_ok

rem b) "python" que esta no PATH (so vale se for 3.14)
for /f "usebackq delims=" %%i in (`python -c "import sys; print(sys.executable) if sys.version_info[:2] == (3, 14) else None" 2^>nul`) do set "PY=%%i"
if defined PY goto :python_ok

rem c) pastas padrao do instalador oficial
for %%p in ("%LOCALAPPDATA%\Programs\Python\Python314\python.exe" "%ProgramFiles%\Python314\python.exe") do (
    if not defined PY if exist %%p set "PY=%%~p"
)
if defined PY goto :python_ok
goto :instalar_python


:python_ok
echo [Summa] Python %PY_MINOR% encontrado: %PY%
set "VENV=%~dp0.venv"
set "VPY=%VENV%\Scripts\python.exe"
set "VPYW=%VENV%\Scripts\pythonw.exe"
set "FIRST=0"

rem ambiente criado por outro Python (ou pasta movida): recria
if exist "%VPY%" (
    "%VPY%" -c "%PY_CHECK%" >nul 2>&1
    if errorlevel 1 (
        echo [Summa] Ambiente antigo ou quebrado. Recriando...
        rmdir /s /q "%VENV%"
    )
)

if not exist "%VPY%" (
    echo [Summa] Criando o ambiente do programa na pasta .venv ...
    "%PY%" -m venv "%VENV%"
    if errorlevel 1 goto :erro_venv
    set "FIRST=1"
)

if "%FIRST%"=="1" (
    echo [Summa] Instalando as dependencias. Na primeira vez pode levar alguns minutos...
    "%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
) else (
    echo [Summa] Verificando as dependencias...
    "%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt
)
if errorlevel 1 goto :erro_pip

echo [Summa] Abrindo o Summa...
start "" "%VPYW%" "%~dp0run.pyw"
exit /b 0


:instalar_python
if "%TRIED_INSTALL%"=="1" goto :erro_reabrir
echo.
echo ============================================================
echo  Python %PY_MINOR% nao foi encontrado neste computador.
echo  Vou baixar o instalador oficial do Python %PY_VERSION%.
echo ============================================================

set "ARCH_ID=%PROCESSOR_ARCHITECTURE%"
if defined PROCESSOR_ARCHITEW6432 set "ARCH_ID=%PROCESSOR_ARCHITEW6432%"
set "ARCH_SUFFIX="
if /i "%ARCH_ID%"=="AMD64" set "ARCH_SUFFIX=-amd64"
if /i "%ARCH_ID%"=="ARM64" set "ARCH_SUFFIX=-arm64"
if not defined ARCH_SUFFIX goto :erro_arch

where curl >nul 2>&1
if errorlevel 1 goto :erro_curl

set "INSTALLER=%TEMP%\python-%PY_VERSION%%ARCH_SUFFIX%.exe"
set "URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%%ARCH_SUFFIX%.exe"
echo Baixando: %URL%
curl.exe -L --fail --progress-bar -o "%INSTALLER%" "%URL%"
if errorlevel 1 goto :erro_download

echo.
echo ************************************************************
echo  ATENCAO - ANTES DE INSTALAR:
echo.
echo    Na primeira tela do instalador, MARQUE a caixinha
echo      "Add python.exe to PATH"
echo    (em versoes antigas: "Add Python to PATH")
echo    e depois clique em "Install Now".
echo ************************************************************
echo.
pause
start "" /wait "%INSTALLER%"
del "%INSTALLER%" >nul 2>&1
set "TRIED_INSTALL=1"
goto :detectar


:erro_reabrir
echo.
echo O Python %PY_MINOR% ainda nao foi encontrado.
echo Se a instalacao terminou agora, FECHE esta janela e de dois cliques em
echo instalador_windows.bat novamente.
goto :erro

:erro_arch
echo.
echo Este computador (%ARCH_ID%) nao e suportado: o Summa precisa de Windows 64 bits.
goto :erro

:erro_curl
echo.
echo O comando curl nao foi encontrado (ele vem com o Windows 10 e 11).
echo Baixe o Python %PY_VERSION% manualmente em:
echo   https://www.python.org/downloads/release/python-3148/
goto :erro

:erro_download
echo.
echo Nao foi possivel baixar o instalador. Verifique a internet ou baixe manualmente em:
echo   https://www.python.org/downloads/release/python-3148/
goto :erro

:erro_venv
echo.
echo Nao foi possivel criar o ambiente (.venv). Veja a mensagem acima.
goto :erro

:erro_pip
if "%FIRST%"=="1" rmdir /s /q "%VENV%" >nul 2>&1
echo.
echo Nao foi possivel instalar as dependencias (requirements.txt). Veja a mensagem acima.
echo Confira a internet e rode este arquivo de novo.
goto :erro

:erro
echo.
pause
exit /b 1
