@echo off
setlocal
title ALPHA - Por que no usa la grafica
cd /d "%~dp0"
echo Esto solo mira. No cambia nada de ALPHA ni de tus datos.
echo Lanza el motor de voz con un segundo de silencio, pidiendole la grafica,
echo y muestra lo que conteste.
echo.
set "VENV=%LOCALAPPDATA%\GELA\ALPHA\voz"
if not exist "%VENV%\Scripts\python.exe" goto sinaudio
set "SALIDA=%~dp0diagnostico-grafica.txt"
set "ALPHA_WHISPER_DEVICE=cuda"
echo === ALPHA: por que no usa la grafica === > "%SALIDA%"
"%VENV%\Scripts\python.exe" -I "motor\audio.py" --probar >> "%SALIDA%" 2>&1
echo. >> "%SALIDA%"
echo === bibliotecas instaladas === >> "%SALIDA%"
"%VENV%\Scripts\python.exe" -I -m pip list >> "%SALIDA%" 2>&1
echo.
type "%SALIDA%"
echo.
echo ---------------------------------------------------------------
echo Esto mismo quedo guardado en:
echo    %SALIDA%
echo Abrelo, copia todo y pegaselo a Claude.
echo ---------------------------------------------------------------
pause
exit /b 0
:sinaudio
echo Prepara primero el motor de voz con ACTIVAR_AUDIO.cmd.
pause
exit /b 1
