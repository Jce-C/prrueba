@echo off
setlocal enabledelayedexpansion
title Compilador Python - Iniciando...

echo.
echo  =========================================
echo   COMPILADOR EDUCATIVO PYTHON
echo  =========================================
echo.

:: Verificar que Python este instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python no esta instalado o no esta en el PATH.
    echo.
    echo  Descargalo desde: https://www.python.org/downloads/
    echo  Asegurate de marcar "Add Python to PATH" al instalar.
    echo.
    pause
    exit /b 1
)

for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo  Python encontrado: %PYVER%

:: Crear entorno virtual si no existe
if not exist ".venv" (
    echo  Creando entorno virtual por primera vez...
    python -m venv .venv
    if errorlevel 1 (
        echo  [ERROR] No se pudo crear el entorno virtual.
        pause
        exit /b 1
    )
)

:: Activar entorno virtual
call .venv\Scripts\activate.bat

:: Instalar dependencias si hace falta
pip show PyQt5 >nul 2>&1
if errorlevel 1 (
    echo  Instalando dependencias (solo la primera vez)...
    pip install -r requirements.txt --quiet
    if errorlevel 1 (
        echo  [ERROR] No se pudieron instalar las dependencias.
        echo  Revisa tu conexion a internet e intenta de nuevo.
        pause
        exit /b 1
    )
    echo  Dependencias instaladas correctamente.
)

echo  Iniciando aplicacion...
echo.
python main.py

if errorlevel 1 (
    echo.
    echo  [ERROR] La aplicacion cerro con un error.
    pause
)

endlocal
