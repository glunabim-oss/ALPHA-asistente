# El oído, vivo

Whisper arrancaba de cero en cada frase. Esto deja de pagar esa preparación.

## El número que lo justifica

Medido en MOONBIM, con la gráfica, una transcripción de 1,4 s:

| | |
|---|---|
| Arrancar Python | 188 ms |
| Cargar las bibliotecas | 228 ms |
| Subir el modelo a la tarjeta | 656 ms |
| **Transcribir de verdad** | **328 ms** |

**Tres cuartas partes era preparación.** Con el oído vivo se paga una vez, así
que una frase pasa a costar sus 328 ms de trabajo, y el turno hablado completo
—transcribir más pensar— baja de unos 2,1 s a algo más de un segundo.

Ese reparto no salió de mirar el código: salió de que el proceso marca sus
etapas y alguien las sumó. El mismo truco que destapó lo del `keep_alive` de
Ollama.

## Lo que cuesta

El modelo se queda en la tarjeta. Whisper small ocupa poco al lado de Qwen,
pero en una 3060 de 12 GB, con el modelo de la vista también cargado, el sitio
no sobra. Por eso:

- **Se retira solo tras cinco minutos sin usarse**, y suelta la tarjeta.
- **Apagarlo en Equipo la suelta en el acto**, no al rato: si lo apagas es
  porque quieres ese sitio para otra cosa.
- **Vuelve solo** en la siguiente frase, pagando la carga una vez más.

## Lo que no hace

- **No se usa antes de saber qué motor va.** El baile de probar la gráfica y
  replegarse al procesador mira el *código de salida* del proceso, y un proceso
  que vive no tiene código de salida hasta que muere. Así que la primera vez se
  oye como siempre, se apunta el motor, y a partir de ahí entra el oído vivo.
- **No se usa para probar Whisper ni para preparar el modelo.** Esos dos existen
  justo para ver que el motor arranca de cero.
- **No deja a ALPHA sorda.** Si el oído muere, no contesta o contesta algo
  ilegible, esa frase se oye por el camino de siempre. Lo peor que pasa es lo
  de antes.

## Cómo se habla con él

Cabecera de JSON con cuántos bytes vienen, y luego los bytes del audio:

```
{"bytes": 38412, "dictate": true}
<38412 bytes de WAV>
```

Va enmarcado así porque **la entrada es una sola y el audio es binario**: sin
decir cuántos bytes vienen no se sabe dónde acaba un audio y empieza el
siguiente. Contesta una línea de JSON por frase.

## Dos fallos que costó encontrar

**El bloqueo mutuo.** En modo vivo el proceso seguía leyendo el audio con
`read()`, que espera a que cierren la entrada — y quien lo arranca la deja
abierta a propósito, para mandarle frases. Los dos esperándose, para siempre.
No lo vio ninguna prueba: lo vio un guion que se colgó dos minutos.

**El reloj que faltaba.** El padre esperaba el aviso de «listo» con
`readline()`, que espera sin límite. Un hijo que se cuelga antes de decir nada
habría colgado a ALPHA con él, porque el límite de tiempo solo se miraba *entre*
líneas. Ahora lo pone un reloj que lo mata, y entonces la tubería se cierra y
`readline()` vuelve.

## Lo que falta por saber

Cuánto se gana de verdad en MOONBIM. Aquí está probado contra un Whisper de
mentira que cuenta sus cargas: tres frases seguidas, **una sola carga**. Lo que
no sé es si el oído vivo le quita sitio al modelo de la vista cuando los dos
están cargados, porque no tengo una NVIDIA donde verlo.
