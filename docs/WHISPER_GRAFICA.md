# Whisper en la gráfica

La medición de MOONBIM, con Ollama ya resuelto:

| | mediana | la peor |
|---|---|---|
| Responder hablando | 1,4 s | 11 s |
| **Transcribir lo dictado** | **3,2 s** | **7,7 s** |

El modelo ya no es el problema: contesta en 1,4 s desde la gráfica, a unas 58 palabras por
segundo. **El que manda ahora es Whisper**, que corría en el procesador porque
`motor/audio.py` lo tenía fijado ahí.

## Cómo se decide ahora

ALPHA **intenta la gráfica una vez y recuerda el resultado**, en un archivo junto al
modelo. Si sale bien, lo apunta y la usa siempre. Si falla, apunta el repliegue y vuelve
al procesador sin volver a intentarlo.

Lo decide el proceso padre, mirando el código de salida, y no el propio proceso de voz.
Eso no es un detalle: cuando faltan las bibliotecas de CUDA, el proceso **se cae entero**
en vez de lanzar un error que se pueda atrapar desde dentro. Solo quien lo lanzó puede
verlo.

Una grabación demasiado corta o en silencio no cuenta como fallo de la gráfica: devuelve
su propio código y no provoca ningún repliegue.

## Lo que hace falta instalar

`ACTIVAR_AUDIO.cmd` instala faster-whisper, pero **no las bibliotecas de CUDA**. Sin
ellas, la gráfica falla, ALPHA se repliega y todo sigue como antes: no se rompe nada,
pero tampoco se gana nada.

Para ganarlo hay que ejecutar **`ACTIVAR_GRAFICA.cmd`**, que es aparte a propósito:
descarga cerca de 1 GB y eso es una decisión tuya, no algo que deba colarse en la
instalación normal. Al terminar borra lo que ALPHA había decidido antes, para que vuelva
a probar.

Después, en Equipo, **Probar Whisper** dice cuál usó: «en la gráfica» o «en la CPU».

## El fallo que casi te cuesta un giga para nada

En Windows, las DLL de CUDA que instala pip van a
`site-packages\nvidia\<algo>\bin`, y **esa carpeta no está en la ruta donde Windows
busca DLL**. Sin hacer nada más, ctranslate2 no las encuentra: la gráfica «no funciona»
por un motivo que no tiene nada que ver con la gráfica, ALPHA apunta el repliegue, y la
descarga de 1 GB no sirve de nada.

ALPHA abre esas carpetas antes de importar nada —ctranslate2 carga sus DLL al
importarse—, y **no adivina el nombre**: busca las que haya bajo `nvidia`, tanto `bin`
como `lib`, porque el reparto cambia entre sistemas. Si Windows rechaza una, las demás
siguen.

La versión de cuDNN tampoco se supone: `ACTIVAR_GRAFICA.cmd` lee el ctranslate2 que
tengas instalado y pide la 9 o la 8 según corresponda. Equivocarse ahí es otra descarga
de un giga que acaba sin poder cargarse.

## Si dice que usó la CPU

Dos caminos, y ninguno necesita una consola.

**Desde ALPHA:** Equipo → Probar Whisper. Debajo aparece por qué se replegó y un botón
**Volver a probar la gráfica**, que olvida lo decidido. El botón sale siempre que ALPHA
haya elegido la CPU, haya apuntado el motivo o no: quien instala las bibliotecas después
tiene que poder reintentar.

**Si hace falta más detalle:** doble clic en `DIAGNOSTICO_GRAFICA.cmd`. Lanza el motor de
voz pidiéndole la gráfica, con un segundo de silencio, y deja todo lo que conteste —más
la lista de bibliotecas instaladas— en `diagnostico-grafica.txt`, junto al programa. No
cambia nada: solo mira.

## Lo que hizo falta de verdad, en MOONBIM

Tres intentos, y el fallo nunca estuvo en la gráfica:

1. **Las DLL de CUDA no estaban en la ruta de búsqueda de Windows.** Resuelto abriendo
   las carpetas antes de importar.
2. **`add_dll_directory` no basta.** Esa lista solo la consulta quien carga con la
   búsqueda extendida, y ctranslate2 pide cuDNN **ya empezada la transcripción** —por eso
   la etapa MODEL pasaba y INFER moría—. Hubo que añadir las carpetas **también al
   `PATH`** del proceso. Esto fue la causa real.
3. **El motor publicaba el tipo del error y no el mensaje**, así que los dos primeros
   intentos se diagnosticaron a ciegas.

El equipo: i5-12400F, RTX 3060 12 GB, `ctranslate2 4.9.4` con `nvidia-cudnn-cu12 9.29` y
`nvidia-cublas-cu12 12.9`.

## El resultado, medido en MOONBIM

| | antes | ahora |
|---|---|---|
| Transcribir lo dictado | 3,1 s | **1,4 s** |
| Responder hablando | — | **687 ms** |
| Responder por escrito | 97 s | **1,5 s** |

Un turno hablado completo —desde que callas hasta que ALPHA empieza a hablar— queda en
unos **2,1 s**. Eso es conversación, no espera.

Los 97 s de la respuesta escrita no eran lentitud del modelo: era Ollama descargándolo de
memoria a los dos minutos, así que cada pregunta pagaba la carga entera otra vez.

## En qué se va una transcripción

Cada transcripción lanza un proceso nuevo que vuelve a cargar Whisper en la tarjeta. Es
deliberado —así la memoria se libera siempre y un fallo no se lleva nada por delante—,
pero significa que parte de ese tiempo es preparación, no trabajo.

ALPHA lo mide: en Equipo, bajo la medición, dice en qué se fue la última. Cada etapa del
proceso de voz apunta el reloj, y un tramo es la resta de dos marcas. Lo que el padre
midió de más es arrancar Python: ese tiempo existe y se cobra, aunque el proceso no lo
vea.

Los tramos son: arrancar Python, cargar las bibliotecas, leer el audio, cargar el modelo
y transcribir. Siempre suman el total: si no sumaran, habría tiempo que nadie explica.
Una etapa que no ocurre no pierde su tiempo —lo hereda la anterior, que es la que de
verdad lo gastó—, y la línea dice si fue una prueba, un dictado o un tramo de reunión,
porque de los tres salen números distintos.

### Medido en MOONBIM, con la gráfica

| | |
|---|---|
| Arrancar Python | 188 ms |
| Cargar las bibliotecas | 228 ms |
| Cargar el modelo en la tarjeta | 656 ms |
| **Transcribir** | **328 ms** |

**Tres cuartas partes del tiempo es preparación.** El trabajo de verdad son 328 ms; lo
demás es montar y desmontar en cada frase. Mantener el proceso vivo entre frases dejaría
una transcripción en unos 330 ms y el turno hablado completo en poco más de un segundo.

Eso cuesta algo: hoy el proceso muere siempre, así que la memoria de la tarjeta se libera
sola y un fallo no se lleva nada por delante. Un proceso que vive entre frases hay que
vigilarlo, retirarlo tras un rato de silencio y levantarlo otra vez si se cae.

## Lo que no sé

No tengo una NVIDIA donde probarlo, así que no sé si esas dos bibliotecas bastan en
Windows 11 con una 3060, ni cuánto se gana en la práctica. Lo que sí está probado es el
repliegue: si no funciona, vuelve solo al procesador y te lo dice.
