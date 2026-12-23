# ALPHA como aplicación de Windows

**Propuesta de trabajo · 23 de diciembre de 2026 · Orienta el desarrollo hacia un programa de escritorio**

ALPHA ya se ejecuta en el PC y no envía datos fuera, pero hasta ahora se usaba como una página en el navegador, con una consola a la vista y un enlace que había que cuidar. El objetivo de esta línea de trabajo es que ALPHA se abra, se use y se cierre como cualquier programa instalado en Windows. No cambia dónde se guardan los datos ni amplía lo que ALPHA puede hacer en el equipo.

Esta propuesta no modifica `docs/ROADMAP.md` para no chocar con la [PR #4](https://github.com/glunabim-oss/ALPHA/pull/4), que reordena esa hoja de ruta hacia la conversación por voz. Las dos líneas son compatibles y la sección 4 explica cómo se cruzan.

## 1. Qué debe poder hacer una persona

Abre ALPHA desde un acceso directo, ve una ventana con el nombre y el icono de ALPHA en la barra de tareas, trabaja, y al cerrar la ventana el programa termina. No ve una barra de direcciones, no administra un enlace y no necesita saber que por dentro hay un servicio local ni un navegador.

## 2. Nivel alcanzado en esta revisión

| Pieza | Estado |
| --- | --- |
| Ventana propia sin barra de direcciones | Hecho. `motor/window.py` abre Edge, o Chrome si no hay Edge, en modo aplicación. |
| Perfil separado del navegador personal | Hecho. `%LOCALAPPDATA%\GELA\ALPHA\ventana`. Sin extensiones ni sesiones del perfil de trabajo, y el permiso del micrófono queda recordado solo para ALPHA. |
| Consola fuera del camino | Hecho. Queda minimizada en la barra de tareas, disponible para el diagnóstico. |
| Cerrar la ventana termina el servicio | Hecho. Antes de detenerse espera a que termine la operación en curso, hasta 180 segundos, para no perder una transcripción. |
| Equipo sin Edge ni Chrome | ALPHA abre una pestaña en el navegador predeterminado y deja la consola a la vista, como en 0.1.0. |

**Lo que todavía delata que no es un programa instalado.** El icono y el nombre en la barra de tareas son los del navegador. Hay que extraer un ZIP y ejecutar un `.cmd`. Dos iniciadores abren dos ALPHA. La consola existe, aunque esté minimizada.

## 3. Niveles pendientes, en orden propuesto

| Nivel | Trabajo | Evidencia de cierre | Horas estimadas |
| --- | --- | --- | ---: |
| N2 | Identidad propia: icono, nombre de ventana y acceso directo en el menú inicio y el escritorio, con `AppUserModelID` para que la barra de tareas agrupe ALPHA y no el navegador. | La ventana y la barra de tareas muestran ALPHA. El acceso directo abre el programa sin pasar por la carpeta. | 3–5 |
| N3 | Un solo ALPHA a la vez. El segundo intento muestra la ventana existente en lugar de levantar otro servicio. | Dos aperturas seguidas dejan un proceso, una ventana y una sola base abierta. | 3–4 |
| N4 | Arranque sin consola: `pythonw.exe`, registro de errores en archivo y un aviso visible si el inicio falla. | Un fallo de Python, de bitácora o de puerto se explica en pantalla, sin consola y sin mensajes perdidos. | 4–6 |
| N5 | Paquete ejecutable con PyInstaller: una carpeta con `ALPHA.exe` que no exige instalar Python. | El ejecutable arranca en un Windows limpio, sin Python previo, y las comprobaciones siguen pasando. | 8–12 |
| N6 | Instalador y actualización: instalación en Archivos de programa, desinstalación limpia y conservación de los datos del perfil entre versiones. | Instalar, actualizar y desinstalar sin tocar `alpha.sqlite` ni `audit.sqlite`. | 8–14 |

**Estimación orientativa.** 6 a 9 horas hasta que ALPHA tenga identidad propia y una sola instancia, que es lo que más se nota. 26 a 41 horas hasta el instalador. No son horas trabajadas ni una fecha comprometida.

**Decisiones que requieren tu opinión antes de N5.** Un ejecutable de PyInstaller pesa del orden de 60 a 80 MB, lo detectan como sospechoso algunos antivirus mientras no esté firmado, y firmarlo tiene un costo anual. La alternativa es mantener la carpeta con el iniciador y resolver solo N2, N3 y N4, que es mucho más barato y cubre casi toda la molestia. También está pendiente elegir entre seguir usando el navegador en modo aplicación o incorporar WebView2 con una dependencia de Python adicional, que daría icono y título propios sin empaquetar nada.

## 4. Relación con la conversación por voz

El trabajo de ventana ayuda al hito de voz y no compite con él. El perfil propio recuerda el permiso del micrófono sin depender del navegador personal, la ventana única evita que una segunda pestaña tome el micrófono, y el cierre ordenado ya espera a que termine la operación en curso, que es justo lo que necesita un turno de voz interrumpido. La medición V0 del plan R01 debería hacerse sobre esta ventana, no sobre una pestaña suelta, para que los tiempos correspondan a lo que usará la persona.

## 5. Límites que no cambian

ALPHA sigue atendiendo solo en 127.0.0.1, sin acceso remoto, sin inicio automático con Windows y sin escucha permanente. La ventana no otorga al modelo ningún control del PC. El enlace con la clave temporal se pasa al navegador como argumento de línea de comandos, igual que antes al abrir el navegador predeterminado, de modo que otro programa del mismo usuario podría leerlo mientras la ventana esté abierta; cerrar ALPHA invalida esa clave, y un programa con ese nivel de acceso al equipo ya tiene otras vías. Queda pendiente evaluar si conviene entregar la clave sin pasar por la línea de comandos.
