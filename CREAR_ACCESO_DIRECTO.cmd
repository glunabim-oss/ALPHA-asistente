@echo off
setlocal
title ALPHA - Acceso directo
cd /d "%~dp0"
if not exist "alpha.py" goto missing
echo Se creara un acceso directo de ALPHA en el menu inicio de este usuario.
echo No se instala nada ni se configura ningun inicio automatico.
choice /C SN /M "Crear tambien un acceso directo en el escritorio"
set "ESCRITORIO=-Escritorio"
if errorlevel 2 set "ESCRITORIO="
call "%~dp0motor\python.cmd"
if errorlevel 1 goto fail
set "ALPHAW=%ALPHAPY:python.exe=pythonw.exe%"
if not exist "%ALPHAW%" set "ALPHAW=%ALPHAPY%"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0motor\acceso_directo.ps1" -Interprete "%ALPHAW%" -Carpeta "%~dp0." %ESCRITORIO%
if errorlevel 1 goto fail
echo.
echo Listo. Abre ALPHA desde el menu inicio. Se abrira sin consola.
echo Si necesitas ver el diagnostico, usa INICIAR_ALPHA.cmd.
pause
exit /b 0
:missing
echo Extrae primero la carpeta completa del ZIP.
:fail
echo No se pudo crear el acceso directo. Revisa el mensaje anterior.
pause
exit /b 1
