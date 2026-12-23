@echo off
setlocal
title ALPHA - Instalar la voz natural
cd /d "%~dp0"
echo.
echo   Esto instala la voz natural de ALPHA.
echo.
echo   Son unos 9 GB en total y tarda un buen rato: PyTorch para tu
echo   grafica (unos 3 GB), el motor de voz, y su modelo (otros 3 GB).
echo   Necesitas ese espacio libre en el disco del sistema.
echo   Sin esto ALPHA habla con la voz de Windows, que suena a robot.
echo.
echo   La voz corre en tu PC. No sale nada a internet al hablar.
echo.
pause
echo.

set "VENV=%LOCALAPPDATA%\GELA\ALPHA\voz"
set "LISTO=%LOCALAPPDATA%\GELA\ALPHA\voz-natural"
if not exist "%VENV%\Scripts\python.exe" (
  echo   Falta el motor de voz. Ejecuta antes ACTIVAR_AUDIO.cmd.
  pause
  exit /b 1
)

echo   [1/4] PyTorch con soporte de grafica...
"%VENV%\Scripts\python.exe" -m pip install --index-url https://download.pytorch.org/whl/cu129 torch torchaudio
if errorlevel 1 (
  echo.
  echo   No se ha podido instalar PyTorch para la grafica. Probando sin ella.
  "%VENV%\Scripts\python.exe" -m pip install torch torchaudio
  if errorlevel 1 goto :malo
)

echo.
echo   [2/4] El motor de voz...
"%VENV%\Scripts\python.exe" -m pip install chatterbox-tts
if errorlevel 1 goto :malo

echo.
echo   [3/4] La marca de agua del audio generado...
rem  Su libreria usa pkg_resources, que desaparecio en setuptools 81. Sin fijar
rem  la version falla con un error que no dice nada.
"%VENV%\Scripts\python.exe" -m pip install resemble-perth "setuptools<81"
if errorlevel 1 goto :malo

echo.
echo   [4/4] Descargando el modelo de voz (unos 3 GB). Esto tarda.
"%VENV%\Scripts\python.exe" -I motor\speak.py --probar
if errorlevel 1 goto :malo

if not exist "%LISTO%" mkdir "%LISTO%"
echo listo> "%LISTO%\listo"
echo.
echo   ------------------------------------------------------------
echo   La voz natural esta lista.
echo.
echo   Abre ALPHA y entra en Equipo para ver si va en la grafica
echo   o en el procesador. En la grafica habla en un segundo o dos;
echo   en el procesador tarda bastante mas.
echo   ------------------------------------------------------------
echo.
pause
exit /b 0

:malo
echo.
echo   Algo ha fallado. Copia lo de arriba y pegaselo a Claude.
pause
exit /b 1
