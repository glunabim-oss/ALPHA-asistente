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
| Icono propio en la ventana y la barra de tareas | Hecho. La ventana de aplicación toma el icono de la página, `ui/icono.svg`, con la misma alfa de la marca. |
| Un solo ALPHA a la vez | Hecho. El segundo iniciador no levanta otro servicio: trae al frente la ventana abierta y termina. El bloqueo lo mantiene Windows mientras viva el proceso, así que una caída no deja ALPHA sin poder abrirse. |
| Acceso directo propio | Hecho. `CREAR_ACCESO_DIRECTO.cmd` crea el acceso en el menú inicio, y en el escritorio si se pide, con el icono `ui/icono.ico` en los cuatro tamaños que usa Windows. No instala nada ni toca el registro. |
| Arranque sin consola | Hecho. El acceso directo usa `pythonw.exe`, así que no aparece ninguna consola. Lo que antes se imprimía queda en `inicio.log`, y un fallo de arranque se avisa con un cuadro de diálogo en lugar de perderse. |
| Equipo sin Edge ni Chrome | ALPHA abre una pestaña en el navegador predeterminado y deja la consola a la vista, como en 0.1.0. |

**Lo que todavía delata que no es un programa instalado.** Hay que extraer el ZIP y ejecutar un `.cmd` una vez para crear el acceso directo, y ALPHA no aparece en «Aplicaciones instaladas» ni se desinstala desde ahí. El nombre que agrupa la ventana en la barra de tareas sigue siendo el del navegador, aunque el icono ya sea el de ALPHA: una ventana de aplicación de Chromium usa un identificador derivado de su dirección, y la dirección de ALPHA cambia de puerto en cada arranque. Resolverlo exige empaquetar, que es lo que la sección 3.1 recomienda posponer.

`INICIAR_ALPHA.cmd` se conserva como arranque de diagnóstico, con la consola a la vista, para cuando algo falla.

## 3. Niveles pendientes, en orden propuesto

| Nivel | Trabajo | Evidencia de cierre | Horas estimadas |
| --- | --- | --- | ---: |
| N5 | Paquete ejecutable con PyInstaller: una carpeta con `ALPHA.exe` que no exige instalar Python. | El ejecutable arranca en un Windows limpio, sin Python previo, y las comprobaciones siguen pasando. | 8–12 |
| N6 | Instalador y actualización: instalación en Archivos de programa, desinstalación limpia y conservación de los datos del perfil entre versiones. | Instalar, actualizar y desinstalar sin tocar `alpha.sqlite` ni `audit.sqlite`. | 8–14 |

**Estimación orientativa.** 16 a 26 horas si se decide empaquetar e instalar. No son horas trabajadas ni una fecha comprometida. Los niveles N2, N3 y N4 ya están hechos: la molestia diaria queda resuelta y lo que falta solo se nota al entregar ALPHA a otra persona.

## 3.1 Recomendación sobre el empaquetado

**No empaquetar todavía.** Quedarse en la carpeta con iniciador y terminar N2 y N4 primero. Las razones, en orden de peso:

1. Un ejecutable sin firmar provoca el aviso «Windows protegió tu PC» de SmartScreen y detecciones de antivirus. Para un usuario que ya tiene Python instalado, eso es peor que el `.cmd` que hay hoy. Firmar tiene un costo anual que no se justifica para un programa de uso interno.
2. El empaquetado no simplifica la parte difícil. El reconocimiento de voz seguirá viviendo en su propio entorno de Python en `%LOCALAPPDATA%`, porque `motor/audio.py` se ejecuta como proceso aparte con el intérprete de ese entorno. Un paquete tendría que convivir con él igual que ahora.
3. Empaquetar cambia cómo se resuelven las rutas de `ui/` y del proceso de voz, así que introduce una clase nueva de fallos justo sobre una candidata que todavía no se ha validado en MOONBIM. Primero hay que saber que rc2 funciona en el equipo real.
4. Lo que más se nota ya está resuelto o es barato: ventana propia, icono, instancia única y, con N4, el arranque sin consola. El ZIP y el `.cmd` solo molestan la primera vez.

Conviene revisar esta recomendación cuando ALPHA se entregue a alguien que no sea el autor, o cuando haya presupuesto para firmar. También queda abierta la alternativa de WebView2 con una dependencia de Python adicional, que daría ventana y título propios sin empaquetar nada.

## 4. Relación con la conversación por voz

El trabajo de ventana ayuda al hito de voz y no compite con él. El perfil propio recuerda el permiso del micrófono sin depender del navegador personal, la ventana única evita que una segunda pestaña tome el micrófono, y el cierre ordenado ya espera a que termine la operación en curso, que es justo lo que necesita un turno de voz interrumpido. La medición V0 del plan R01 debería hacerse sobre esta ventana, no sobre una pestaña suelta, para que los tiempos correspondan a lo que usará la persona.

## 5. Límites que no cambian

El acceso directo no configura ningún inicio automático con Windows: ALPHA solo se abre cuando la persona lo abre. `inicio.log` guarda la hora y el resultado de cada arranque, y nunca el enlace con la clave de la sesión, que sigue viviendo únicamente en memoria, en la consola cuando la hay y en la línea de comandos del navegador.

ALPHA sigue atendiendo solo en 127.0.0.1, sin acceso remoto, sin inicio automático con Windows y sin escucha permanente. La ventana no otorga al modelo ningún control del PC. El enlace con la clave temporal se pasa al navegador como argumento de línea de comandos, igual que antes al abrir el navegador predeterminado, de modo que otro programa del mismo usuario podría leerlo mientras la ventana esté abierta; cerrar ALPHA invalida esa clave, y un programa con ese nivel de acceso al equipo ya tiene otras vías. Queda pendiente evaluar si conviene entregar la clave sin pasar por la línea de comandos.
