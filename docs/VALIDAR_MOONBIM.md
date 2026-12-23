# Validar en MOONBIM

Media hora. El objetivo no es que todo salga bien: es **saber qué sale mal y cuánto
tarda**. Un fallo encontrado aquí vale más que una función nueva.

Todo lo de abajo se ha probado en Linux, con micrófono y modelos simulados. **Nada de
esto se ha ejecutado nunca en Windows.**

---

## Antes de empezar: la copia

Si ya usas ALPHA en MOONBIM y tienes cosas dentro, **saca una copia primero**, con la
versión que ya tienes instalada:

> Memoria → Copia de seguridad → Descargar una copia

Guárdala fuera del PC. Esta versión cambia dónde se guardan los apuntes y añade una
columna a la base: no debería tocar nada de lo tuyo, y hay pruebas de ello, pero la
copia tarda diez segundos y la tranquilidad es gratis.

Si es la primera vez que lo instalas, sáltate esto.

## Instalar

1. En GitHub, en la rama `claude/voz-acciones-1797991469`, botón **Code → Download ZIP**.
2. Extrae el ZIP en una carpeta nueva, **vacía**.
3. Dentro, ejecuta `INICIAR_ALPHA.cmd` (el de consola a la vista: si algo falla, se lee).

Si algo falla aquí, **para y cuéntamelo**: lo demás no importa hasta que arranque.

---

## Los siete pasos

Anota lo que pase, aunque sea «bien». Si algo se rompe, **sigue con el resto**: cuantos
más puntos, mejor sé dónde está el problema.

**1 · Arranca.** ¿Se abre la ventana? ¿Con el icono de ALPHA en la barra de tareas o con
el del navegador? ¿Sale alguna pantalla de bienvenida de Edge? ¿Te saluda con lo de hoy?

**2 · Equipo.** ¿Reconoce la RTX 3060? Pulsa **Probar Whisper** y di una frase.
→ **Este es el número que más importa.** ¿Cuánto tarda?

**3 · Habla.** Pulsa **Conversar**, di «voy a llamar Luna a mi próxima mascota», espera
la respuesta, y pregunta «¿qué nombre elegí?». Tiene que responder «Luna».
→ ¿Cuánto pasa entre que callas y empieza a hablar? ¿Se oye a sí mismo y se responde?

**4 · Ordena.** Dictando, sin tocar nada: «apunta que los filtros del VEX-03 son F7»,
«recuérdame llamar a Hidrotec dentro de dos minutos», «qué tengo pendiente».
→ **Lo que más me interesa: ¿cuántas entiende a la primera?** Si una falla, dime la
frase exacta que te transcribió.

**5 · Espera dos minutos.** Tiene que avisarte del recordatorio, una sola vez.

**6 · Una reunión.** Reuniones → **Grabar la reunión**. Habla cuatro o cinco minutos (la
radio vale). Mira si la transcripción aparece por tramos **mientras** hablas o se queda
atrás. Para, y pulsa **Generar borrador de acta**.
→ ¿Se acumula la cola? ¿Cuánto tarda el acta?

**7 · Un documento.** Memoria → arrastra un Word o un .txt que tengas. Luego pregúntale
por algo que ponga dentro.

---

## Lo nuevo de esta noche: cuatro pasos más

Estos no estaban cuando escribí los siete de arriba. Ninguno se ha ejecutado
nunca en Windows.

**8 · Manda en el equipo.** Pon música y di, uno por uno: «sube el volumen»,
«baja el volumen», «siguiente canción», «pausa».
→ ¿Hace algo? ¿Cuánto sube cada «sube el volumen»: se nota, o hay que repetirlo?
Y la que vigilo: di **«sube el volumen del VEX-03»**. Eso **no** debe tocar el
sonido — en climatización el volumen es caudal de aire.

**9 · Salir a internet.** Está **apagado**. Primero, con él apagado, pregunta «qué
tiempo hace»: tiene que decir que está apagado y dónde se enciende. Luego, en
**Equipo · Salir a internet**, enciéndelo y pon tu ciudad.
→ «Qué tiempo hace», «va a llover mañana», «qué tiempo hace en Bilbao».
→ Y «qué es un recuperador de calor»: **esa es la que no he podido probar**.
Wikipedia me bloquea desde aquí por IP compartida, así que es la primera vez que
esa llamada se ejecuta de verdad. Si falla, pégame lo que diga.

**10 · Que vea la pantalla.** Esto pide una descarga de **6 GB**, así que es el
último y es opcional. **Equipo · Que ALPHA vea tu pantalla** → Descargar.
Luego abre Revit o lo que sea y di «mira la pantalla y dime qué hay».
→ **¿Cuánto tarda?** Y lo que de verdad quiero saber: **¿acierta leyendo un
diálogo de Windows en español?** Si no acierta con eso, la función no sirve para
lo que la querrías, y mejor saberlo antes de darle más vueltas.

**11 · Encadenar.** **«Mira la pantalla y apunta el error»**, primero escrito y
luego dicho. Tiene que mirar, apuntar lo que vea, y decírtelo: dos pasos que no
pediste uno a uno.
**14 · La tecla.** Con Revit o el navegador delante, pulsa **Ctrl + Alt +
Espacio**.
→ ALPHA tiene que venir al frente y ponerse a escuchar. Es lo único de todo esto
que no he podido probar ni una vez: `RegisterHotKey` solo existe en Windows. Si
no pasa nada, mira **Equipo** — dirá si la tecla la tiene cogida otro programa.
Y si tarda varios segundos, dímelo: está explicado en `docs/TECLA.md`.

**13 · Redactar.** En **Redactar**, un correo a un proveedor de verdad sobre algo
que ALPHA tenga apuntado. Léelo entero.
→ Lo que quiero saber no es si la tubería funciona —eso está probado— sino si
**Qwen escribe un correo que mandarías**. Si la prosa es mala, dímelo con el
texto: el tono se arregla en el prompt, pero necesito ver qué sale de verdad.

**12 · El oído vivo.** Dicta tres cosas seguidas y mira **Equipo · Medir**.
→ La primera frase paga la carga; de la segunda en adelante, no. Si la mediana
de «Transcribir lo dictado» no baja de 1,4 s a algo cerca de 0,4 s, dímelo: es
la mejora más grande que hay sobre la mesa y la tengo sin estrenar.

→ **Y aquí el número que más me importa de todos:** ¿cuánto tarda un turno
hablado ahora, comparado con el paso 3? Hablando, ALPHA lleva encima la lista de
herramientas en cada frase. Si se nota lento, apágalo en **Equipo · Herramientas
al hablar** y dime cuánto cambia. Esa comparación decide si se queda encendido.

---

## Y al final, la medición

Equipo → **Qué tarda ALPHA en este PC** → **Medir** → **Copiar la medición**, y me la
pegas aquí. Eso me da los números de todo lo que hiciste, medidos por el propio ALPHA en
tu máquina, sin cronómetro.

Si el portapapeles no funciona, aparece el texto abajo para copiarlo a mano.

---

## Qué te pido que me cuentes

De todo lo anterior, si solo te da tiempo a tres cosas:

1. **Cuántas órdenes dictadas entiende a la primera** (pasos 4 y 8), con la frase
   exacta que te transcribió cuando falle.
2. **Si la conversación hablada se siente usable** (paso 3). Eso no sale de
   ningún número y es tuyo: si hay que esperar cuatro segundos por frase, el
   bucle de voz está mal diseñado y hay que rehacerlo antes de añadir nada más.
3. **Cuánto tarda un turno hablado con herramientas, y sin ellas** (paso 11).
   Es la única decisión de diseño que tengo sin resolver por no poder medirla.


1. La medición pegada.
2. Qué se rompió, con lo que dijera el mensaje.
3. De las órdenes del paso 4, cuántas entendió y qué entendió mal.
4. Si la conversación hablada se sintió **usable** o lenta. Esa es tu respuesta, no un
   número: si hay que esperar cuatro segundos a cada frase, el diseño del bucle de voz
   está mal y hay que rehacerlo antes de seguir añadiendo nada.

---

## Si las respuestas tardan

Equipo → **Qué tarda ALPHA en este PC** → **Medir**. Debajo de la tabla, ALPHA dice
dónde está corriendo el modelo y en qué se fue el tiempo de la última respuesta. Eso
distingue dos problemas que se parecen pero no se arreglan igual:

- **«61 s en cargar el modelo»** → Ollama lo había descargado de memoria. ALPHA ahora le
  pide que lo mantenga media hora, así que esto debería desaparecer a partir del segundo
  turno. Si vuelve a aparecer en cada respuesta, hay algo que lo está echando.
- **«en la memoria del PC, sin usar la gráfica»** → Ollama no está usando la 3060. Ahí es
  donde está el grueso: unas 4 palabras por segundo en vez de unas 50.
- **«repartido»** → el modelo no cabe entero en la gráfica. Con 12 GB, Qwen3 8B debería
  caber; si sale repartido, algo más está ocupando la tarjeta.

El número que importa es **las palabras por segundo**. Por debajo de 10, una conversación
hablada no fluye por mucho que se afine el resto.

## Cómo de suelta habla

`motor/local.py` tiene ahora tres temperaturas, una por cada cosa que hace el
modelo:

| | valor | por qué |
|---|---|---|
| `HEAT_TALK` | 0,7 | conversar |
| `HEAT_TOOLS` | 0,35 | elegir herramienta y contestar en la misma vuelta |
| `HEAT_LOOK` | 0,1 | leer una pantalla |

**Ninguno está medido en MOONBIM.** El 0,18 que había antes venía de la entrega
original, cuando ALPHA era un cuaderno que recitaba datos; para conversar es muy
bajo, y a esa temperatura un asistente contesta siempre igual. 0,7 es el rango
normal para conversar, no un número que yo haya visto funcionar con Qwen aquí.

Qué mirar, hablando:

- **Si repite la misma frase** o suena plano, súbelo: 0,8.
- **Si se inventa datos** —una fecha, un caudal, un nombre de proveedor—,
  bájalo: 0,5. Inventar un dato es mucho peor que sonar plano.
- **Si se salta pasos o pide herramientas mal**, baja `HEAT_TOOLS` a 0,2. Una
  llamada mal formada se descarta entera, así que se nota en que ALPHA dice que
  hizo algo menos de lo que pediste.

Se cambian a mano en `motor/local.py`; no hay ajuste en pantalla todavía,
precisamente porque el número bueno no se sabe.
