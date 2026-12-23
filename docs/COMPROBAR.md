# Comprobarlo todo de una vez

## Por qué existe

ALPHA se escribe en Linux y corre en Windows. PowerShell, las teclas del
sistema, CUDA, Whisper y el motor de voz **no se pueden ejecutar donde se
escriben**. Las 655 pruebas de siempre no los tocan: prueban la lógica, los
contratos y la ventana, que es justo lo que casi nunca falla.

El resultado fue el 23 de diciembre: cuatro fallos encontrados **de uno en
uno, por el usuario, usándolo**, con una descarga de ZIP entre cada uno. La
captura de pantalla llevaba meses sin funcionar y nadie lo sabía.

| Lo que falló ese día | Lo habría visto esto |
|---|---|
| La captura: `-args` no es válido con `-Command` | sí |
| El modelo de vista nunca constaba como instalado | sí |
| La voz caía al procesador sin avisar | sí |
| Elegir un oído sin descargar dejaba a ALPHA sin dictado | sí |
| La voz de Windows entraba de tapadillo | sí |

## Cómo se usa

Doble clic en **`COMPROBAR_TODO.cmd`**. Tarda un par de minutos: carga el oído
y la voz de verdad, no los imita.

Prueba doce cosas, **sigue aunque alguna falle** —un fallo tapado por el
anterior es lo que convierte veinte minutos en un día— y deja un informe en
`%LOCALAPPDATA%\GELA\ALPHA\comprobacion.json`.

No cambia nada tuyo: la captura se borra, las teclas de volumen suben y bajan
una vez, y la tecla de llamada se suelta al terminar.

## Lo que no cubre

- **Que el modelo sea listo.** Comprueba que contesta y cuánto tarda, no si lo
  que dice sirve.
- **Que Whisper entienda tu voz.** Transcribe un segundo de silencio: prueba la
  tubería, no el acierto.
- **La ventana.** Eso sí se prueba en el navegador, antes de cada entrega.

## Las pruebas automáticas en Windows

`.github/workflows/windows.yml` ejecuta las pruebas en un Windows de verdad en
cada subida a `main` y en cada PR. Coge la clase de fallo del `-args`: PowerShell,
las rutas de Windows, los finales de línea de los `.cmd`.

**Solo se activa con el repositorio público.** En uno privado cada minuto de
Windows cuenta doble contra los 2.000 gratis al mes; en uno público son
ilimitados.

### Lo que encontró en su primera pasada

Dos pruebas que solo pasaban por correr en Linux:

- `listen()` devuelve `False` fuera de Windows y `True` dentro. La prueba
  afirmaba `False`, así que comprobaba el sistema operativo, no la regla.
- **`show_message()` abre `MessageBoxW`, que es modal.** La prueba lo llamaba
  de verdad: en Windows abrió un cuadro de diálogo y esperó media hora a que
  alguien pulsara Aceptar. En Linux `ctypes.windll` no existe y la llamada se
  cae sola, así que estaba en verde. En MOONBIM habría abierto un cuadro en
  mitad de las pruebas.

Lo mismo pasaba con `focus_existing_window()`, que recorre el escritorio de
verdad con `EnumWindows`.

### Y entonces pasó

Con las dos arregladas, el 23 de diciembre a las 19:57: **673 pruebas, 0 fallos,
en un Windows de verdad, en 3 minutos y 25 segundos.** Es la primera vez que las
pruebas de ALPHA se ejecutan enteras fuera de Linux.

Dónde se va el tiempo, que era la otra incógnita:

| | Windows | Linux |
|---|---|---|
| `test_blackbox` (46 pruebas, servidor HTTP real) | **98,1 s** | 6,9 s |
| `test_pending` | 14,6 s | 0,5 s |
| `test_memory` | 12,2 s | 0,4 s |
| **total** | **179 s** | 11 s |

No era el antivirus ni las bases SQLite: es que **levantar y cerrar un socket en
Windows cuesta unas quince veces más**. `test_blackbox` arranca un servidor de
verdad por prueba, y se lleva más de la mitad del tiempo él solo. Tres minutos
es perfectamente aceptable para un CI, así que se queda como está.

Lo que un Windows de GitHub **no** tiene: gráfica, micrófono y Ollama. Por eso
las dos cosas se complementan y ninguna sustituye a la otra.


## La primera pasada en MOONBIM

23 de diciembre, 20:58 UTC. **10 de 12.**

Lo que funcionó por primera vez, después de semanas sin poder probarlo:

| | |
|---|---|
| Captura de pantalla | 135 KB |
| Mirar la pantalla | leyó «Captura de pantalla, teclado, mensaje.» en 74,1 s |
| Oído transcribiendo | **en cuda** |
| El modelo contesta | 0,2 s |

Los dos fallos, y lo que enseñaron:

**«Voz natural hablando: No ha salido audio.» — 63,6 segundos.** El plazo por
frase estaba en 60. Con Ollama, el oído y el modelo de vista ocupando la
gráfica, la voz cayó al procesador, donde una frase son decenas de segundos, y
ALPHA mató el motor a mitad. El dato que lo explicaba —los 63,6 segundos—
estaba en el JSON y no en el mensaje.

Peor: el motivo se perdió entero. `say()` tenía **un camino que devolvía «nada»
sin apuntar por qué**, justo el que tocó. Por eso el informe decía «No ha salido
audio.» y punto. Ahora el plazo son 180 segundos, cada salida apunta su motivo,
y el informe dice dónde quedó cargada la voz.

**«Tecla de llamada: Esa combinación ya la usa otro programa.»** Cierto, y un
callejón: hay otras tres y el informe no las probaba. Ahora las prueba todas y
dice cuál está libre.

Las dos son la misma lección: **un fallo sin motivo no es un diagnóstico.**
