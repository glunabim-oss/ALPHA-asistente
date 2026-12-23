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

rem El mismo Python con el que arranca ALPHA. Antes esto buscaba un venv que
rem no existe y caia en "python" a secas, que en Windows suele abrir la tienda
rem de Microsoft: habria dado doce fallos por el motivo equivocado.
call "%~dp0motor\python.cmd"
if errorlevel 1 goto fail

echo.
"%ALPHAPY%" -E -s -B -u -m motor.selftest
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
exit /b %CODIGO%

:fail
echo.
echo   No se ha encontrado Python. Ejecuta antes INICIAR_ALPHA.cmd.
echo.
pause
exit /b 1
