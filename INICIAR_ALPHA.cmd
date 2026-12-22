@echo off
setlocal
title ALPHA - GELA Engineering Lab
cd /d "%~dp0"
if not exist "alpha.py" goto missing
call "%~dp0motor\python.cmd"
if errorlevel 1 goto fail
"%ALPHAPY%" -E -s -B -u "alpha.py"
if errorlevel 1 goto fail
exit /b 0
:missing
echo Extrae primero la carpeta completa del ZIP.
:fail
echo No se inicio ALPHA. Conserva este mensaje para diagnostico.
pause
exit /b 1
