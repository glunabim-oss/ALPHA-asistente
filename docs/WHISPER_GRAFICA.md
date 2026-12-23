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

## Lo que no sé

No tengo una NVIDIA donde probarlo, así que no sé si esas dos bibliotecas bastan en
Windows 11 con una 3060, ni cuánto se gana en la práctica. Lo que sí está probado es el
repliegue: si no funciona, vuelve solo al procesador y te lo dice.
