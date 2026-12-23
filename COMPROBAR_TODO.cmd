@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

echo.
echo   Esto prueba TODO lo que solo se puede probar en tu PC: la captura de
echo   pantalla, la tecla de llamada, el oido, la voz, Ollama y el modelo que
echo   mira la pantalla. No cambia nada tuyo.
echo.
echo   Tarda un par de minutos: carga el oido y la voz de verdad.
echo.
pause

set "VENV=%LOCALAPPDATA%\GELA\ALPHA\entorno"
set "PY=%VENV%\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

echo.
"%PY%" -I -m motor.selftest
set CODIGO=%ERRORLEVEL%

echo.
echo   ---------------------------------------------------------------
if "%CODIGO%"=="0" (
  echo   Todo funciona.
) else (
  echo   Algo no funciona. El informe esta en:
  echo      %LOCALAPPDATA%\GELA\ALPHA\comprobacion.json
  echo   Copia lo de arriba, o manda ese archivo.
)
echo   ---------------------------------------------------------------
echo.
pause
