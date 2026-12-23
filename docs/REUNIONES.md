# Grabar una reunión

Hasta ahora las reuniones vivían de un archivo: había que grabar el audio con otra
cosa, importarlo y transcribirlo de una sentada. **Grabar la reunión** lo hace desde
ALPHA, en este PC, y la transcripción va apareciendo mientras la reunión ocurre.

## Por qué por tramos

Una hora de audio no se transcribe de una sentada: en un PC sin ayuda de la tarjeta
gráfica puede tardar más que la propia reunión, y durante todo ese rato no se ve nada.
ALPHA graba en **tramos de dos minutos** y transcribe cada uno en cuanto termina, así
que la transcripción crece sola y cada línea lleva su marca `[hh:mm:ss]` desde el
comienzo de la reunión. El borrador del acta ya sabía leer esas marcas.

## Los tramos se solapan a propósito

Entre parar un grabador y arrancar el siguiente se pierde audio. Para que no se pierda,
ALPHA **arranca el tramo siguiente segundo y medio antes de cerrar el anterior**, de
modo que dos tramos seguidos se pisan un poco. La consecuencia se ve en la
transcripción: **alguna palabra sale dos veces** en la costura entre tramos. Es a
propósito, y es el lado bueno del trato: oír una frase repetida se arregla en dos
segundos, y perder la frase en la que se acordó algo no se arregla.

## Qué pasa si este PC no sigue el ritmo

Si la transcripción tarda más de lo que dura un tramo, los tramos se van acumulando en
una cola. ALPHA **lo dice** en cuanto hay tres esperando: sigue grabando igual y se
pone al día cuando se para. Nada se descarta por ir con retraso.

- Si el equipo está ocupado con otra tarea, el tramo **espera y se reintenta**, no se
  pierde.
- Si un tramo falla al transcribirse, se dice **en qué minuto fue** y la reunión sigue.
- Si el micrófono se cae, se deja de grabar y se dice. No se sigue a ciegas.
- **Parar espera al tramo a medias**, que es el que tiene lo último que se dijo, antes
  de dar la reunión por transcrita.
- Un tramo en el que nadie habló no escribe una línea en blanco.

## Las reuniones se quedan

Hasta ahora solo cabía **una** reunión por proyecto: empezar otra borraba la anterior
tras un aviso, y si no habías descargado el Word, se perdía. Ahora **Guardar y empezar
otra** la archiva y deja el panel limpio para la siguiente.

Las guardadas se ven en **Memoria · Reuniones guardadas**, con el día en que fueron. De
cada una: **Ver**, que la vuelve a abrir en el panel, y **Word**, que descarga su acta.
Y `/busca` las mira también, diciendo de qué reunión sale cada pasaje: para eso se
guardan.

Dos detalles que importan:

- **Volver a guardar una reunión abierta la actualiza, no la duplica.** Dos actas de la
  misma reunión son memoria que miente. Si al actualizar no escribes nombre, conserva el
  que tenía.
- **Sin nombre, se llama por su primera línea con algo que decir**, saltándose los
  encabezados: dos reuniones llamadas «ACUERDOS» no se distinguen.

## Los pendientes que el acta deja escritos

**Sacar los pendientes** lee el acta y propone lo que queda por hacer. Lo importante
está en el verbo: **propone**. Nada se apunta hasta que lo marcas y pulsas «Apuntar lo
marcado». El modelo no escribe en tu proyecto; tú sí.

Dos cosas no las decide el modelo:

- **Las fechas.** Las lee la misma regla de siempre, la que no adivina. «Antes del
  viernes» es un plazo; lo que no encaja se queda sin fecha y se ve así en la lista.
- **Lo que no está en el acta no sale.** Si las palabras de una propuesta no están
  escritas en el texto, se cae antes de llegar a la pantalla. Se exigen dos tercios de
  las palabras con peso: pedirlas todas tiraba acuerdos de verdad por una conjugación
  («entregar» frente a «entrega»), y no pedir casi ninguna dejaba pasar lo inventado.

Un pendiente inventado dentro de un acta es peor que uno que falte, porque tiene cara
de acuerdo. Por eso el filtro es estricto y por eso **si falta algo, lo apuntas tú**.

## Lo que no hace

- **No separa quién habla.** La transcripción es un texto corrido.
- **No avisa a los presentes.** Eso es tuyo: la pantalla lo recuerda antes de empezar.
- **No sube nada a ningún sitio.** El audio se graba y se transcribe en este PC, y no
  se guarda como archivo: una vez transcrito el tramo, el audio se descarta.
- Mientras se graba una reunión no se puede conversar con ALPHA: el micrófono y el
  reconocimiento de voz son los mismos.

## Dónde está cada cosa

| Pieza | Qué hace |
| --- | --- |
| `ui/meeting.js` | El reparto en tramos, la cola y los reintentos. No toca el micrófono ni la red, así que una reunión de una hora se prueba en milisegundos (`tests/meeting.test.js`). |
| `ui/alpha.js` | El micrófono, el solape entre tramos y la pantalla. |
| `motor/harness.py` | La herramienta `audio`, la misma que ya usaba importar un archivo. |
