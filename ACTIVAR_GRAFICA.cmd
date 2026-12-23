@echo off
setlocal
title ALPHA - Whisper en la grafica
cd /d "%~dp0"
echo Opcional. Hoy Whisper transcribe en el procesador: unos 3 segundos por frase.
echo En una NVIDIA puede ir bastante mas rapido, pero hacen falta las bibliotecas
echo de CUDA, que ocupan cerca de 1 GB y se descargan ahora.
echo.
echo Si no funciona no se rompe nada: ALPHA lo intenta una vez, lo apunta y
echo vuelve al procesador solo.
choice /C SN /M "Descargar las bibliotecas de CUDA"
if errorlevel 2 exit /b 0
set "VENV=%LOCALAPPDATA%\GELA\ALPHA\voz"
if not exist "%VENV%\Scripts\python.exe" goto sinaudio
"%VENV%\Scripts\python.exe" -I -m pip install --only-binary=:all: "nvidia-cublas-cu12" "nvidia-cudnn-cu12==9.*"
if errorlevel 1 goto fail
rem Olvidar lo que se decidio antes, para que vuelva a probar la grafica.
del /q "%LOCALAPPDATA%\GELA\ALPHA\whisper-small\motor" 2>nul
echo.
echo Listo. En ALPHA abre Equipo y pulsa Probar Whisper: dira si uso la grafica.
pause
exit /b 0
:sinaudio
echo Prepara primero el motor de voz con ACTIVAR_AUDIO.cmd.
pause
exit /b 1
:fail
echo No se pudieron descargar las bibliotecas. Comprueba Internet.
echo ALPHA sigue funcionando en el procesador.
pause
exit /b 1
