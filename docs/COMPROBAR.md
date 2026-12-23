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
