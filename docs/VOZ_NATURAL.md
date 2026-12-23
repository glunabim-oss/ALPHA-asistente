# La voz de ALPHA

Hasta la 0.1.1 ALPHA hablaba con `speechSynthesis` del navegador, es decir con
«Microsoft Helena», una voz de concatenación de 2010. Gabriel la describió como
«horrible, 0 natural, muy robótica», y tenía razón.

## Qué se probó, y por qué se descartó

Se escucharon **veintitrés** muestras en español, todas generadas y enviadas
para que las juzgara él: yo no puedo oírlas, así que la elección no podía ser
mía.

| motor | resultado |
|---|---|
| **Piper** (MIT) | Rápido (170 ms) y pequeño (63 MB), pero sus cuatro voces españolas no convencieron. |
| **Kokoro** (Apache 2.0) | Más suave. Su mezcla de vectores permitió acercarse, pero chocó con un techo. |
| **Chatterbox** (MIT, Resemble AI) | El elegido. |

El techo de Kokoro merece quedar escrito: su única voz femenina en español
(`ef_dora`) es la que menos suena a mujer, y es justo la que hay que subir para
quitar el acento de las voces inglesas. Se probó una escalera entera (40, 50,
60, 70, 80, 100 % de voz española), sumar dos voces femeninas a la vez, y subir
el tono con `pitch_shift`. Su veredicto: «se pierde lo femenino». No hay
proporción que tenga las dos cosas, porque son la misma palanca.

## Lo que se usa

Chatterbox Multilingual, hablando español, **imitando un timbre** en vez de
mezclar vectores: así el timbre viene de un audio y la fonética del motor, que
es lo que resolvió lo que Kokoro no podía.

```
referencia   motor/voz-alpha.wav   9 s, 24 kHz
emoción      0.8
soltura      0.3   (cfg_weight; más bajo, menos leído)
variedad     0.8   (temperature)
```

**La referencia importa más que los ajustes.** Con un audio de referencia plano
la voz sale plana por mucho que subas la emoción: Chatterbox no copia solo el
timbre, copia la manera de hablar. Las muestras 1, 2 y 3 del último barrido
subían la emoción sobre una referencia plana y siguieron sonando planas; la 4,
la elegida, parte de una referencia ya expresiva.

`motor/voz-alpha.wav` es **audio sintético**, generado por el propio Chatterbox.
No es ninguna persona real, y eso es deliberado: clonar la voz de alguien sin su
permiso no se hace, y la de la actriz de «Her» menos, que es el caso que ella
llevó contra OpenAI en 2024.

## Por qué este proceso vive, y Whisper no

Whisper arranca y muere en cada frase a propósito: libera la tarjeta y un fallo
no se lleva nada por delante. Aquí no se puede hacer igual. Cargar este modelo
tarda unos segundos y ALPHA habla muchas veces por minuto: un proceso por frase
pagaría esa carga **cada vez**.

Así que `motor/speak.py` vive mientras ALPHA viva. Lee una línea de JSON por la
entrada —no por la línea de órdenes, porque el texto viene del usuario y de su
modelo— y contesta dónde dejó el WAV.

Quien lo arranca vigila que siga vivo, y **ALPHA nunca se queda muda**: si la
voz natural no está instalada, no arranca, se cae o tarda, `say()` devuelve
`None` y la ventana usa la del navegador.

## Dos fallos que encontró probarlo

**La barra de progreso llenaba la tubería.** El motor pinta una barra por
`stderr` en cada frase. Nadie la leía, así que la tubería se llenaba y el
proceso se quedaba bloqueado escribiendo: ALPHA muda para siempre, sin decir por
qué, tras unas cuantas frases. Se apaga la barra con `TQDM_DISABLE=1` **y**
además se vacía `stderr` en un hilo, porque el motor suelta avisos propios y
basta uno largo para repetir el problema.

**Un motor vivo pero callado costaba 90 segundos.** Si el proceso arrancaba, no
decía que estuviera listo y seguía vivo, el bucle de espera leía líneas vacías
hasta agotar la espera entera, con el procesador al máximo. Ahora corta en
cuanto `stderr` se acaba.

Los dos los encontró escribir las pruebas y mirar la salida real del motor, no
el código.

## Lo que cuesta

- **Unos 3 GB**: PyTorch, el motor y su modelo. Lo instala `ACTIVAR_VOZ_NATURAL.cmd`.
- **Necesita la gráfica.** En un procesador tarda del orden de 20 s por frase, que
  no sirve para conversar. En una RTX 3060 deberían ser uno o dos segundos — sin
  medir todavía.
- **Comparte la tarjeta con Qwen**, que ya ocupa unos 5 GB de los 12.
- **Lleva marca de agua.** Resemble marca todo el audio generado para que pueda
  identificarse como sintético. No se quita.
- Su librería de marca de agua usa `pkg_resources`, que desapareció en
  setuptools 81, así que el instalador fija `setuptools<81`. Sin eso falla con un
  error que no dice nada.

## Enganchada a la ventana

`say` es una herramienta del arnés y va en la **plaza pesada**, la misma que
Whisper. No es por prudencia: comparten la tarjeta, y en una conversación van
uno detrás de otro de todas formas (se transcribe, se piensa, se habla).

Cuando hay voz natural el servidor contesta con `audio/wav` y la ventana lo
reproduce; cuando no la hay contesta con un dato (`{"natural": false}`) y la
ventana usa la del navegador. La ventana se entera por el `Content-Type`, no
por adivinarlo.

Una vez que falla, **no se vuelve a pedir** en esa sesión: pedir audio cien
veces a algo que no está es gastar un viaje por frase.

Cortar la voz corta las dos: `speechSynthesis.cancel()` no para un `<audio>`,
así que `silence()` para también el que suene. Y si le cortas **mientras ALPHA
genera** el audio, ya no empieza a sonar.

### Los tres casos, comprobados en un navegador de verdad

| voz natural | voz de Windows | qué pasa |
|---|---|---|
| sí | sí | habla ALPHA; el navegador no interviene |
| no | sí | habla el navegador, sin aviso |
| no | no | **no suena nada y se dice en pantalla** |

El tercero era un fallo: ALPHA se quedaba muda sin explicar por qué, que es
justo lo que este diseño decía evitar. Ahora avisa y nombra el instalador.

Y el banco de pruebas tenía a su vez un fallo que lo escondía:
`window.speechSynthesis` es de **solo lectura**, así que sustituirlo por
asignación no hacía nada y las tres pruebas usaban la voz real del contenedor,
que no tiene ninguna. Hasta arreglarlo con `Object.defineProperty`, el repliegue
no se había comprobado de verdad, aunque el guion dijera que sí.

## Lo que falta

Medir en MOONBIM cuánto tarda de verdad por frase con la gráfica.


## Por qué el instalador trae PyTorch dos veces

`chatterbox-tts` **fija la versión de PyTorch al dedillo** (`torch==2.6.0`).

El instalador hacía lo que parece lógico: traer primero PyTorch del índice de
CUDA y luego el motor. Eso no funciona. pip ve que el motor exige otra versión,
tira la que acababa de bajar, y pone la fijada **desde PyPI** — que en Windows
es la de procesador. Resultado: tres gigas tirados y una voz lenta, **sin que
nada lo diga**.

Así que el orden es al revés:

1. Se instala el motor y deja puesto el PyTorch que él quiere.
2. `motor/torchver.py` dice qué versión quedó.
3. Esa misma versión se vuelve a traer del índice de CUDA.

El índice no se puede fijar a ciegas: `cu128` y `cu129` **no tienen** torch
2.6.0 para Windows. Se prueban `cu126`, `cu124` y `cu118`, de la más nueva a la
más vieja, y se queda la primera que exista. Si ninguna la tiene, lo dice y la
voz va por el procesador.

Al final el instalador **mira dónde habló de verdad** (`ALPHA_SPEAK_OK cuda`) y
te lo dice. Que una voz se instale en el procesador sin avisar es el mismo
fallo que tuvimos con Whisper.


## Dos fallos que solo aparecieron instalando en Windows

### La voz no viajaba con el programa

`motor/voz-alpha.wav` **es** la voz de ALPHA: el audio del que el motor copia
timbre y manera de hablar. Sin él no arranca.

`.gitignore` tenía `*.wav`, puesto para que las grabaciones de nadie acaben en
el repositorio. Esa regla se llevó por delante el único WAV que es el programa.

Aquí todo pasaba, porque el archivo existe en la máquina donde se escribe. En
el ZIP no estaba, y la instalación fallaba **al final, tras nueve gigas**:

```
FileNotFoundError: ...\motor\voz-alpha.wav
```

`tests/test_shipped.py` lo vigila ahora, y no solo para la voz: cualquier dato
que el código abra por su nombre tiene que estar versionado.

### pip decía «already satisfied» y dejaba el de procesador

El paso 2 pedía `torch==2.6.0` al índice de CUDA. pip **mira solo el número**:
con un 2.6.0 de procesador ya puesto le parece satisfecho y no cambia nada. El
registro lo decía sin lugar a dudas:

```
Requirement already satisfied: torch==2.6.0 ...
ALPHA_SPEAK_READY cpu
```

Se pide la versión **con la marca de la compilación**, `torch==2.6.0+cu126`,
que para pip sí es otra versión. Y si lo que hay ya es de CUDA, el paso se
salta en vez de rehacerlo.


## «Instalé la voz y se sigue oyendo la antigua»

Tres cosas lo causaban, y las tres eran mías.

### Un fallo condenaba la sesión entera

La ventana guardaba `natural = false` en cuanto una llamada fallaba, **y no lo
volvía a intentar nunca**. Si la primera frase fallaba —el motor cargándose, la
tarjeta llena, una frase lenta— ALPHA se quedaba con la voz de Windows **hasta
cerrarlo**, aunque la natural funcionara perfectamente a partir del segundo
intento.

Ahora solo se rinde si el servidor dice que **no está instalada**. Si está
instalada y una frase no sale, la siguiente se vuelve a intentar.

### El repliegue era mudo

Caía en Helena sin decir nada. Ahora lo dice una vez, con el motivo:

> Hablo con la voz de Windows: Esa frase no ha salido (OutOfMemory).

O, si no está instalada, con lo que hay que ejecutar.

### Una frase sin respuesta colgaba el turno

`say()` escribía la frase y hacía `readline()`, **que espera sin límite**.
`PHRASE = 60` estaba declarado y no se usaba en ninguna parte. En el procesador
una frase tarda decenas de segundos, así que eso no es una formalidad.

## Si te sigue sonando Helena

En **Equipo**:

1. **La voz de ALPHA → Comprobar.** Dice si está instalada y, si no, qué
   ejecutar.
2. **Quién ocupa la gráfica.** La voz pide unos 3,5 GB. Si están ocupados,
   pulsa **Soltar la gráfica** y prueba otra vez.
3. Y mira lo que diga el aviso al hablar: ahora lleva el motivo.


## Por qué había que pulsar F5 en cada arranque

Dos cosas, y las dos mías.

### El modelo se cargaba en la primera frase

Cargar el motor de voz son decenas de segundos. Eso se pagaba en la **primera
frase**, que por tanto salía por la voz de Windows. Y como la ventana se rendía
tras un fallo, se quedaba con Helena hasta recargar.

Ahora la voz **se calienta al abrir ALPHA**, en segundo plano. El arranque no
espera: si tarda, lo que tarda es la voz, no la ventana.

### La voz de Windows entraba de tapadillo

Entraba ante cualquier tropiezo —el motor cargando, una frase lenta— y lo hacía
en silencio. Con la natural instalada **ya no habla**: si una frase no sale, se
dice en el aviso y la siguiente se vuelve a intentar.

El texto está en pantalla de todos modos, así que perder una frase hablada no
pierde nada. Lo que sí perdía era quince minutos de conversación sonando a
robot sin que nadie dijera por qué.

Sin la voz natural instalada, Helena sigue hablando: ahí sí es lo único que hay.
