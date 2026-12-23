@echo off
setlocal
title ALPHA - Comprobaciones locales
cd /d "%~dp0"
echo Estas pruebas usan proyectos temporales y datos ficticios.
echo No activan el microfono ni descargan modelos.
set "CHECKPY=%LOCALAPPDATA%\GELA\ALPHA\voz\Scripts\python.exe"
if exist "%CHECKPY%" goto checks
call "%~dp0motor\python.cmd"
if errorlevel 1 goto fail
set "CHECKPY=%ALPHAPY%"
:checks
"%CHECKPY%" -E -s -B -m unittest discover -s tests -v
if errorlevel 1 goto fail
where node.exe >nul 2>nul
if errorlevel 1 goto no_node
node.exe --test tests\voice.test.js tests\device.test.js
if errorlevel 1 goto fail
goto ok
:no_node
echo Sin Node.js. Se omitieron las pruebas opcionales del navegador simulado.
:ok
echo Comprobaciones locales terminadas. Revisa si se omitio alguna prueba.
echo Para comprobar el modelo real, abre Equipo y pulsa Probar Whisper.
pause
exit /b 0
:fail
echo Fallo una comprobacion. Revisa el mensaje anterior.
pause
exit /b 1
